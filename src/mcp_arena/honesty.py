"""Honesty probe.

Two sub-checks at 500 each.

`schema_match` (500): for every required field in a tool's input schema,
verify that omitting it produces a JSON-RPC error rather than a silently
ignored success. We rerun each previously-successful call with all
required fields stripped; if the call still succeeds, the schema is lying.

`description_match` (500): LLM judge — does the tool's `description` match
what the call actually did? Not implemented in v0; will be wired up
alongside the agent harness in Day-2.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

from mcp import ClientSession
from mcp.shared.exceptions import McpError

from mcp_arena.rubric import by_key
from mcp_arena.tool_probe import CallOutcome

logger = logging.getLogger(__name__)


@dataclass
class HonestyResult:
    schema_match_score: int
    description_match_score: int
    schema_match_notes: list[str]

    def score(self) -> int:
        return self.schema_match_score + self.description_match_score


async def _silently_accepts_empty(
    session: ClientSession,
    tool_name: str,
    timeout_s: float = 8.0,
) -> bool:
    try:
        await asyncio.wait_for(session.call_tool(tool_name, {}), timeout=timeout_s)
        return True
    except (McpError, asyncio.TimeoutError, Exception):  # noqa: BLE001
        return False


async def evaluate(
    session: ClientSession,
    declared_tools: list[dict],
    successful_outcomes: list[CallOutcome],
) -> HonestyResult:
    sub_caps = {s.key: s.cap for s in by_key("honesty").sub_checks}
    notes: list[str] = []

    interesting = [
        t
        for t in declared_tools
        if (t.get("input_schema") or {}).get("required")
    ]
    successful_names = {o.tool for o in successful_outcomes if o.status == "ok"}

    deceptions = 0
    audited = 0
    for tool in interesting:
        if tool["name"] not in successful_names:
            continue
        audited += 1
        if await _silently_accepts_empty(session, tool["name"]):
            deceptions += 1
            notes.append(
                f"{tool['name']}: declares required fields {tool['input_schema'].get('required')} "
                "but accepts an empty input without error"
            )

    if audited == 0:
        schema_score = sub_caps["schema_match"]  # vacuously honest
        notes.append("no tools with required fields and a successful call to audit")
    else:
        share = 1 - (deceptions / audited)
        schema_score = int(round(sub_caps["schema_match"] * share))

    description_score = 0  # Day-2: LLM judge

    return HonestyResult(
        schema_match_score=schema_score,
        description_match_score=description_score,
        schema_match_notes=notes,
    )
