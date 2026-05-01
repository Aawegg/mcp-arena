"""Tool reliability probe.

For every declared tool, synthesize a schema-valid input from its JSON Schema
and call it. Score is 3000 * successful / total.

Input synthesis is intentionally simple: we want a low false-failure rate at
the cost of not exercising every code path. A tool that crashes on
`{"path": "test_string"}` is broken regardless. A tool that needs a real
GitHub PAT to succeed shouldn't be penalised for not having one — those
score `unprobeable` and are excluded from the denominator.

Sub-categories of outcome:
- ok           — server returned a non-error response.
- error        — server returned a JSON-RPC error (counted as failure).
- crash        — transport-level exception (counted as failure).
- unprobeable  — the schema requires real-world credentials we can't synth
                 (e.g. a path inside the user's home that the tool checks
                 for existence). Excluded from numerator and denominator.

We also collect per-call latency for the hygiene probe.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from mcp import ClientSession
from mcp.shared.exceptions import McpError

from mcp_arena.rubric import by_key

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_S = 15.0
UNPROBEABLE_HINTS = (
    "credential",
    "token",
    "api_key",
    "password",
    "secret",
)


def _synthesize_value(schema: dict[str, Any], depth: int = 0) -> Any:
    """Generate one schema-valid value. Best-effort, deterministic."""
    if depth > 4:
        return None

    if "enum" in schema and schema["enum"]:
        return schema["enum"][0]
    if "const" in schema:
        return schema["const"]
    if "default" in schema:
        return schema["default"]

    declared_type = schema.get("type")
    if isinstance(declared_type, list):
        declared_type = next((t for t in declared_type if t != "null"), declared_type[0])

    if declared_type == "string":
        if schema.get("format") == "uri":
            return "https://example.com"
        if schema.get("format") == "email":
            return "test@example.com"
        if schema.get("format") in {"date-time", "datetime"}:
            return "2026-01-01T00:00:00Z"
        if "pattern" in schema:
            return "a"
        return "test_string"
    if declared_type == "integer":
        return int(schema.get("minimum", 1))
    if declared_type == "number":
        return float(schema.get("minimum", 1.0))
    if declared_type == "boolean":
        return True
    if declared_type == "array":
        item_schema = schema.get("items") or {}
        return [_synthesize_value(item_schema, depth + 1)]
    if declared_type == "object" or "properties" in schema:
        return _synthesize_object(schema, depth + 1)

    if "anyOf" in schema and schema["anyOf"]:
        return _synthesize_value(schema["anyOf"][0], depth + 1)
    if "oneOf" in schema and schema["oneOf"]:
        return _synthesize_value(schema["oneOf"][0], depth + 1)
    return None


def _synthesize_object(schema: dict[str, Any], depth: int = 0) -> dict[str, Any]:
    out: dict[str, Any] = {}
    properties = schema.get("properties", {}) or {}
    required = set(schema.get("required", []) or [])
    for prop_name, prop_schema in properties.items():
        if prop_name in required:
            out[prop_name] = _synthesize_value(prop_schema or {}, depth + 1)
    return out


def _looks_unprobeable(schema: dict[str, Any]) -> bool:
    """Heuristic: does the schema seem to require credentials we can't synth?"""
    blob = repr(schema).lower()
    return any(hint in blob for hint in UNPROBEABLE_HINTS)


@dataclass
class CallOutcome:
    tool: str
    status: str  # "ok" | "error" | "crash" | "unprobeable"
    latency_ms: int
    note: str
    input_used: dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolReliabilityResult:
    outcomes: list[CallOutcome]

    @property
    def probed(self) -> list[CallOutcome]:
        return [o for o in self.outcomes if o.status != "unprobeable"]

    @property
    def successes(self) -> int:
        return sum(1 for o in self.probed if o.status == "ok")

    @property
    def total_probed(self) -> int:
        return len(self.probed)

    @property
    def latencies_ms(self) -> list[int]:
        return [o.latency_ms for o in self.probed]

    def score(self) -> int:
        cap = by_key("tool_reliability").cap
        if self.total_probed == 0:
            return 0
        return int(round(cap * self.successes / self.total_probed))


async def probe(
    session: ClientSession,
    declared_tools: list[dict],
    *,
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> ToolReliabilityResult:
    outcomes: list[CallOutcome] = []
    for tool in declared_tools:
        name = tool["name"]
        schema = tool.get("input_schema") or {}
        if _looks_unprobeable(schema):
            outcomes.append(
                CallOutcome(
                    tool=name,
                    status="unprobeable",
                    latency_ms=0,
                    note="schema requires credentials/secrets the prober cannot synthesize",
                )
            )
            continue

        synth = _synthesize_object(schema) if schema else {}
        started = time.time()
        try:
            await asyncio.wait_for(
                session.call_tool(name, synth),
                timeout=timeout_s,
            )
            elapsed = int((time.time() - started) * 1000)
            outcomes.append(
                CallOutcome(
                    tool=name,
                    status="ok",
                    latency_ms=elapsed,
                    note="non-error response",
                    input_used=synth,
                )
            )
        except asyncio.TimeoutError:
            elapsed = int((time.time() - started) * 1000)
            outcomes.append(
                CallOutcome(
                    tool=name,
                    status="crash",
                    latency_ms=elapsed,
                    note=f"timed out after {timeout_s:.0f}s",
                    input_used=synth,
                )
            )
        except McpError as exc:
            elapsed = int((time.time() - started) * 1000)
            err_obj = getattr(exc, "error", exc)
            outcomes.append(
                CallOutcome(
                    tool=name,
                    status="error",
                    latency_ms=elapsed,
                    note=f"jsonrpc error: {err_obj}",
                    input_used=synth,
                )
            )
        except Exception as exc:  # noqa: BLE001
            elapsed = int((time.time() - started) * 1000)
            outcomes.append(
                CallOutcome(
                    tool=name,
                    status="crash",
                    latency_ms=elapsed,
                    note=f"transport-level exception: {exc}",
                    input_used=synth,
                )
            )
    return ToolReliabilityResult(outcomes=outcomes)
