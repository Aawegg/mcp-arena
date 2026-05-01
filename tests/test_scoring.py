"""Scoring math: assemble fake probe results, assert ScoreCard math is correct."""

from __future__ import annotations

from mcp_arena.conformance import ConformanceResult, SubCheckResult
from mcp_arena.honesty import HonestyResult
from mcp_arena.hygiene import HygieneResult
from mcp_arena.rubric import TOTAL_CAP
from mcp_arena.scoring import build
from mcp_arena.tool_probe import CallOutcome, ToolReliabilityResult


def _full_conformance() -> ConformanceResult:
    return ConformanceResult(
        sub_checks=[
            SubCheckResult("initialize", 500, 500, "ok"),
            SubCheckResult("tools_list", 500, 500, "ok"),
            SubCheckResult("resources_list", 500, 500, "ok"),
            SubCheckResult("prompts_list", 500, 500, "ok"),
        ],
        declared_tools=[
            {"name": "echo", "description": "echo", "input_schema": {"type": "object"}}
        ],
        declared_resources=[],
        declared_prompts=[],
    )


def _all_pass_tool_reliability() -> ToolReliabilityResult:
    return ToolReliabilityResult(
        outcomes=[
            CallOutcome(tool="echo", status="ok", latency_ms=120, note="ok"),
        ]
    )


def _full_hygiene() -> HygieneResult:
    return HygieneResult(
        latency_p95_ms=120,
        latency_score=250,
        error_format_score=250,
        shutdown_score=250,
        stderr_score=250,
    )


def _full_honesty() -> HonestyResult:
    return HonestyResult(
        schema_match_score=500,
        description_match_score=0,
        schema_match_notes=[],
    )


def test_total_caps_at_full_minus_skipped_categories():
    card = build(
        server_name="srv",
        server_command="cmd",
        model="gemini-3.1-pro-preview",
        conformance=_full_conformance(),
        tool_reliability=_all_pass_tool_reliability(),
        hygiene=_full_hygiene(),
        honesty=_full_honesty(),
    )
    # Conformance 2000 + tool_reliability 3000 + agent_task 0 (skipped)
    # + hygiene 1000 + honesty 500 (description_match deferred) = 6500
    assert card.total == 6500
    # available excludes skipped agent_task (3000)
    assert card.available == TOTAL_CAP - 3000  # 7000


def test_partial_tool_reliability_proportional():
    tools = ToolReliabilityResult(
        outcomes=[
            CallOutcome(tool="a", status="ok", latency_ms=100, note=""),
            CallOutcome(tool="b", status="error", latency_ms=100, note=""),
            CallOutcome(tool="c", status="ok", latency_ms=100, note=""),
            CallOutcome(tool="d", status="unprobeable", latency_ms=0, note=""),
        ]
    )
    card = build(
        server_name="srv",
        server_command="cmd",
        model="gemini-3.1-pro-preview",
        conformance=_full_conformance(),
        tool_reliability=tools,
        hygiene=_full_hygiene(),
        honesty=_full_honesty(),
    )
    tool_cat = next(c for c in card.per_category if c.key == "tool_reliability")
    # 2 of 3 probed succeeded => 2000/3 == 2000 rounded
    assert tool_cat.score == 2000


def test_agent_task_is_marked_skipped_in_v0():
    card = build(
        server_name="srv",
        server_command="cmd",
        model="gemini-3.1-pro-preview",
        conformance=_full_conformance(),
        tool_reliability=_all_pass_tool_reliability(),
        hygiene=_full_hygiene(),
        honesty=_full_honesty(),
    )
    agent = next(c for c in card.per_category if c.key == "agent_task")
    assert agent.skipped is True
    assert agent.score == 0


def test_all_five_categories_present():
    card = build(
        server_name="srv",
        server_command="cmd",
        model="gemini-3.1-pro-preview",
        conformance=_full_conformance(),
        tool_reliability=_all_pass_tool_reliability(),
        hygiene=_full_hygiene(),
        honesty=_full_honesty(),
    )
    keys = {c.key for c in card.per_category}
    assert keys == {
        "conformance",
        "tool_reliability",
        "agent_task",
        "hygiene",
        "honesty",
    }
