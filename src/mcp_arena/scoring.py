"""Combine probe results into a single ScoreCard.

The card is honest about partial benches. v0 does not yet run the agent
harness, so the `agent_task` category lands as 0. The card therefore reports:

- `total`           : raw sum across all five categories (0..10000)
- `available`       : sum of caps across categories that *did* run (0..10000)
- `coverage_total`  : raw / 10000 (the headline "out of 10000")
- `coverage_run`    : raw / available (honest, until agent harness ships)

When the agent harness lands in Day-2, both numbers will agree.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from mcp_arena.conformance import ConformanceResult
from mcp_arena.honesty import HonestyResult
from mcp_arena.hygiene import HygieneResult
from mcp_arena.rubric import CATEGORIES, TOTAL_CAP, by_key
from mcp_arena.tool_probe import ToolReliabilityResult


class CategoryScore(BaseModel):
    key: str
    name: str
    cap: int
    score: int
    skipped: bool = False
    notes: list[str] = Field(default_factory=list)


class ScoreCard(BaseModel):
    schema_version: str = "1.0"
    server_name: str
    server_command: str
    generated_at: str
    model: str
    arena_version: str = "0.1.0"

    total: int
    available: int
    cap: int = TOTAL_CAP

    per_category: list[CategoryScore]
    declared_tool_count: int
    declared_resource_count: int
    declared_prompt_count: int
    tool_success: int
    tool_probed: int
    tool_unprobeable: int
    p95_latency_ms: int

    artefacts: dict[str, Any] = Field(default_factory=dict)


def _conformance_category(result: ConformanceResult) -> CategoryScore:
    cat = by_key("conformance")
    return CategoryScore(
        key=cat.key,
        name=cat.name,
        cap=cat.cap,
        score=result.total,
        notes=[f"{s.key}: {s.note}" for s in result.sub_checks],
    )


def _tool_reliability_category(result: ToolReliabilityResult) -> CategoryScore:
    cat = by_key("tool_reliability")
    notes = [
        f"{o.tool}: {o.status} ({o.latency_ms}ms) — {o.note}"
        for o in result.outcomes
    ]
    return CategoryScore(
        key=cat.key,
        name=cat.name,
        cap=cat.cap,
        score=result.score(),
        notes=notes,
    )


def _agent_task_category() -> CategoryScore:
    cat = by_key("agent_task")
    return CategoryScore(
        key=cat.key,
        name=cat.name,
        cap=cat.cap,
        score=0,
        skipped=True,
        notes=["v0 does not run the agent harness; lands in Day-2"],
    )


def _hygiene_category(result: HygieneResult) -> CategoryScore:
    cat = by_key("hygiene")
    return CategoryScore(
        key=cat.key,
        name=cat.name,
        cap=cat.cap,
        score=result.score(),
        notes=[
            f"latency_p95: {result.latency_p95_ms}ms ({result.latency_score}/250)",
            f"clean_shutdown: {result.shutdown_score}/250",
            f"error_format: {result.error_format_score}/250",
            f"stderr_quiet: {result.stderr_score}/250",
        ],
    )


def _honesty_category(result: HonestyResult) -> CategoryScore:
    cat = by_key("honesty")
    return CategoryScore(
        key=cat.key,
        name=cat.name,
        cap=cat.cap,
        score=result.score(),
        notes=[
            f"schema_match: {result.schema_match_score}/500",
            f"description_match: {result.description_match_score}/500 (Day-2)",
            *result.schema_match_notes,
        ],
    )


def build(
    *,
    server_name: str,
    server_command: str,
    model: str,
    conformance: ConformanceResult,
    tool_reliability: ToolReliabilityResult,
    hygiene: HygieneResult,
    honesty: HonestyResult,
) -> ScoreCard:
    categories: list[CategoryScore] = [
        _conformance_category(conformance),
        _tool_reliability_category(tool_reliability),
        _agent_task_category(),
        _hygiene_category(hygiene),
        _honesty_category(honesty),
    ]
    total = sum(c.score for c in categories)
    available = sum(c.cap for c in categories if not c.skipped)

    return ScoreCard(
        server_name=server_name,
        server_command=server_command,
        generated_at=datetime.now(timezone.utc).isoformat(),
        model=model,
        total=total,
        available=available,
        per_category=categories,
        declared_tool_count=len(conformance.declared_tools),
        declared_resource_count=len(conformance.declared_resources),
        declared_prompt_count=len(conformance.declared_prompts),
        tool_success=tool_reliability.successes,
        tool_probed=tool_reliability.total_probed,
        tool_unprobeable=len([o for o in tool_reliability.outcomes if o.status == "unprobeable"]),
        p95_latency_ms=hygiene.latency_p95_ms,
        artefacts={
            "tools": [
                {
                    "name": t["name"],
                    "description": (t.get("description") or "")[:160],
                }
                for t in conformance.declared_tools
            ],
        },
    )


def _ensure_categories_present(card: ScoreCard) -> None:
    """Guard against silent rubric drift."""
    expected = {c.key for c in CATEGORIES}
    seen = {c.key for c in card.per_category}
    missing = expected - seen
    if missing:
        raise RuntimeError(f"ScoreCard is missing categories: {missing}")
