"""Hygiene probe: latency, error format, stderr quietness, clean shutdown.

Sub-checks total to 1000.

Latency credit is binary: did the p95 of the tool-reliability calls come in
under MCP_ARENA_LATENCY_BUDGET_MS (default 5000)?

Error format and stderr-quietness are inferred from the outcomes that the
tool_probe collected: any McpError counted as `error` status with a
JSON-RPC envelope is good citizenship; transport-level crashes are bad.
The full stderr stream is captured by the underlying transport but we don't
have a hook to it yet — so for v0 we credit `stderr_quiet` proportionally
to the share of crashes (no crashes = full credit). Day-2 work to plumb
through the real stderr capture.

Clean shutdown is awarded when the runner's context manager exited without
raising on the way out; we re-credit it from the bench loop.
"""

from __future__ import annotations

import os
import statistics
from dataclasses import dataclass

from mcp_arena.rubric import by_key
from mcp_arena.tool_probe import ToolReliabilityResult

DEFAULT_LATENCY_BUDGET_MS = 5000


def _budget_ms() -> int:
    raw = os.environ.get("MCP_ARENA_LATENCY_BUDGET_MS")
    return int(raw) if raw else DEFAULT_LATENCY_BUDGET_MS


@dataclass
class HygieneResult:
    latency_p95_ms: int
    latency_score: int
    error_format_score: int
    shutdown_score: int
    stderr_score: int

    def score(self) -> int:
        return (
            self.latency_score
            + self.error_format_score
            + self.shutdown_score
            + self.stderr_score
        )


def _p95(values: list[int]) -> int:
    if not values:
        return 0
    if len(values) == 1:
        return values[0]
    return int(statistics.quantiles(values, n=20)[-1])  # 95th percentile


def evaluate(
    tool_result: ToolReliabilityResult,
    *,
    clean_exit: bool,
    saw_unstructured_error: bool,
) -> HygieneResult:
    sub_caps = {s.key: s.cap for s in by_key("hygiene").sub_checks}
    budget = _budget_ms()
    latencies = tool_result.latencies_ms
    p95 = _p95(latencies)
    latency_score = sub_caps["latency_p95"] if (p95 and p95 <= budget) else 0

    error_format_score = 0 if saw_unstructured_error else sub_caps["error_format"]
    shutdown_score = sub_caps["clean_shutdown"] if clean_exit else 0

    crash_share = (
        sum(1 for o in tool_result.probed if o.status == "crash")
        / max(1, tool_result.total_probed)
    )
    stderr_score = int(round(sub_caps["stderr_quiet"] * (1 - crash_share)))

    return HygieneResult(
        latency_p95_ms=p95,
        latency_score=latency_score,
        error_format_score=error_format_score,
        shutdown_score=shutdown_score,
        stderr_score=stderr_score,
    )
