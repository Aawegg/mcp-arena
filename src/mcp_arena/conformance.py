"""Schema-conformance probe.

Four sub-checks, 500 points each, summing to 2000 (the conformance cap).

We connect, then ask the server to enumerate its capabilities. The first
question is whether each catalogue endpoint returns sane data. The second
is whether catalogue endpoints the server *did not* advertise correctly
return the standard MCP "method not found" error rather than crashing or
hanging.

`ClientSession.initialize()` is already called by `runner.connect`, so by
the time we get here the handshake half has succeeded. We still credit the
initialize sub-check because reaching this function is observable proof.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from mcp import ClientSession
from mcp.shared.exceptions import McpError

from mcp_arena.rubric import by_key

logger = logging.getLogger(__name__)


@dataclass
class SubCheckResult:
    key: str
    cap: int
    score: int
    note: str


@dataclass
class ConformanceResult:
    sub_checks: list[SubCheckResult]
    declared_tools: list[dict]
    declared_resources: list[dict]
    declared_prompts: list[dict]

    @property
    def total(self) -> int:
        return sum(s.score for s in self.sub_checks)


def _award(key: str, cap: int, ok: bool, note: str) -> SubCheckResult:
    return SubCheckResult(key=key, cap=cap, score=cap if ok else 0, note=note)


def _is_method_not_found(err: McpError) -> bool:
    """JSON-RPC 'method not found' is code -32601."""
    err_obj = getattr(err, "error", None)
    code = getattr(err_obj, "code", None)
    return code == -32601


async def probe(session: ClientSession) -> ConformanceResult:
    sub_caps = {s.key: s.cap for s in by_key("conformance").sub_checks}
    results: list[SubCheckResult] = []

    results.append(
        _award(
            "initialize",
            sub_caps["initialize"],
            ok=True,  # runner.connect awaited initialize() before yielding
            note="initialize handshake completed in runner.connect",
        )
    )

    declared_tools: list[dict] = []
    try:
        tools_resp = await session.list_tools()
        declared_tools = [
            {
                "name": t.name,
                "description": getattr(t, "description", None) or "",
                "input_schema": getattr(t, "inputSchema", None) or {},
            }
            for t in tools_resp.tools
        ]
        ok = bool(declared_tools) and all(
            isinstance(t["input_schema"], dict) for t in declared_tools
        )
        note = f"{len(declared_tools)} tool(s); all have JSON schemas"
        results.append(_award("tools_list", sub_caps["tools_list"], ok, note))
    except Exception as exc:  # noqa: BLE001
        logger.warning("tools/list failed: %s", exc)
        results.append(
            _award(
                "tools_list",
                sub_caps["tools_list"],
                ok=False,
                note=f"tools/list raised: {exc}",
            )
        )

    declared_resources: list[dict] = []
    try:
        resources_resp = await session.list_resources()
        declared_resources = [
            {"uri": str(r.uri), "name": getattr(r, "name", None)}
            for r in resources_resp.resources
        ]
        results.append(
            _award(
                "resources_list",
                sub_caps["resources_list"],
                ok=True,
                note=f"resources/list returned {len(declared_resources)} entr(y/ies)",
            )
        )
    except McpError as exc:
        if _is_method_not_found(exc):
            results.append(
                _award(
                    "resources_list",
                    sub_caps["resources_list"],
                    ok=True,
                    note="server correctly reports 'method not found' for resources/list",
                )
            )
        else:
            results.append(
                _award(
                    "resources_list",
                    sub_caps["resources_list"],
                    ok=False,
                    note=f"resources/list errored ({getattr(exc, 'error', exc)})",
                )
            )
    except Exception as exc:  # noqa: BLE001
        results.append(
            _award(
                "resources_list",
                sub_caps["resources_list"],
                ok=False,
                note=f"resources/list crashed: {exc}",
            )
        )

    declared_prompts: list[dict] = []
    try:
        prompts_resp = await session.list_prompts()
        declared_prompts = [
            {"name": p.name, "description": getattr(p, "description", None)}
            for p in prompts_resp.prompts
        ]
        results.append(
            _award(
                "prompts_list",
                sub_caps["prompts_list"],
                ok=True,
                note=f"prompts/list returned {len(declared_prompts)} entr(y/ies)",
            )
        )
    except McpError as exc:
        if _is_method_not_found(exc):
            results.append(
                _award(
                    "prompts_list",
                    sub_caps["prompts_list"],
                    ok=True,
                    note="server correctly reports 'method not found' for prompts/list",
                )
            )
        else:
            results.append(
                _award(
                    "prompts_list",
                    sub_caps["prompts_list"],
                    ok=False,
                    note=f"prompts/list errored ({getattr(exc, 'error', exc)})",
                )
            )
    except Exception as exc:  # noqa: BLE001
        results.append(
            _award(
                "prompts_list",
                sub_caps["prompts_list"],
                ok=False,
                note=f"prompts/list crashed: {exc}",
            )
        )

    return ConformanceResult(
        sub_checks=results,
        declared_tools=declared_tools,
        declared_resources=declared_resources,
        declared_prompts=declared_prompts,
    )
