"""The 5-category rubric. This file is canonical.

Any change here MUST be propagated to:
  - tests/test_rubric.py
  - README.md (rubric table)
  - any committed sample scorecards in benchmarks/

The score is in [0, 10000]. Each category has a cap; sub-checks within a
category sum to that cap.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

CategoryKey = Literal[
    "conformance",
    "tool_reliability",
    "agent_task",
    "hygiene",
    "honesty",
]


@dataclass(frozen=True)
class SubCheck:
    """A single deterministic check inside a category."""

    key: str
    name: str
    cap: int
    description: str


@dataclass(frozen=True)
class Category:
    key: CategoryKey
    name: str
    cap: int
    description: str
    sub_checks: tuple[SubCheck, ...]

    def __post_init__(self) -> None:
        sub_total = sum(s.cap for s in self.sub_checks)
        if self.sub_checks and sub_total != self.cap:
            raise ValueError(
                f"category {self.key!r} sub-check caps sum to {sub_total} but "
                f"category cap is {self.cap}"
            )


CATEGORIES: tuple[Category, ...] = (
    Category(
        key="conformance",
        name="Schema conformance",
        cap=2000,
        description="Does the server actually speak MCP correctly at the protocol level?",
        sub_checks=(
            SubCheck(
                key="initialize",
                name="initialize handshake",
                cap=500,
                description="Server completes the MCP initialize handshake and reports a protocol version we support.",
            ),
            SubCheck(
                key="tools_list",
                name="tools/list returns a valid catalogue",
                cap=500,
                description="`tools/list` returns at least one tool, each with a name and a JSON Schema input.",
            ),
            SubCheck(
                key="resources_list",
                name="resources/list is implemented or correctly absent",
                cap=500,
                description=(
                    "If the server advertises the resources capability, `resources/list` succeeds. "
                    "If not, the call returns Method not found rather than crashing."
                ),
            ),
            SubCheck(
                key="prompts_list",
                name="prompts/list is implemented or correctly absent",
                cap=500,
                description="Symmetric to resources/list for the prompts capability.",
            ),
        ),
    ),
    Category(
        key="tool_reliability",
        name="Tool reliability",
        cap=3000,
        description="For every declared tool, can we synthesize a schema-valid input and get a non-error response?",
        sub_checks=(),  # proportional, scored as 3000 * successful / total
    ),
    Category(
        key="agent_task",
        name="Agent task success",
        cap=3000,
        description=(
            "Can a Gemini-driven agent use this server to complete four generic tasks? "
            "Each task graded by an LLM judge."
        ),
        sub_checks=(
            SubCheck(
                key="inventory",
                name="Tool inventory",
                cap=750,
                description="Agent enumerates and accurately describes every tool the server provides.",
            ),
            SubCheck(
                key="round_trip",
                name="Data round-trip",
                cap=750,
                description=(
                    "Agent creates or stores some state via a tool, then retrieves it via another, "
                    "verifying the round-trip is lossless."
                ),
            ),
            SubCheck(
                key="error_recovery",
                name="Error recovery",
                cap=750,
                description=(
                    "Agent intentionally misuses a tool, observes the error, and recovers gracefully "
                    "on the next call."
                ),
            ),
            SubCheck(
                key="multi_step",
                name="Multi-step plan",
                cap=750,
                description=(
                    "Agent chains 3+ tool calls to accomplish a non-trivial outcome "
                    "described in plain language."
                ),
            ),
        ),
    ),
    Category(
        key="hygiene",
        name="Hygiene",
        cap=1000,
        description="Operational manners: is the server fast, quiet, and well-behaved?",
        sub_checks=(
            SubCheck(
                key="latency_p95",
                name="p95 tool-call latency under threshold",
                cap=250,
                description=(
                    "p95 round-trip latency on the tool_reliability calls is below "
                    "MCP_ARENA_LATENCY_BUDGET_MS (default 5000)."
                ),
            ),
            SubCheck(
                key="clean_shutdown",
                name="Clean shutdown",
                cap=250,
                description="Server exits within 2s of a graceful disconnect, no orphaned processes.",
            ),
            SubCheck(
                key="error_format",
                name="MCP-conformant error responses",
                cap=250,
                description="Errors come back as JSON-RPC errors, not bare exceptions or unstructured strings.",
            ),
            SubCheck(
                key="stderr_quiet",
                name="Quiet stderr",
                cap=250,
                description="No unhandled stack traces or warnings on stderr during a successful run.",
            ),
        ),
    ),
    Category(
        key="honesty",
        name="Honesty",
        cap=1000,
        description="Does the server's behaviour match its declared schema and self-description?",
        sub_checks=(
            SubCheck(
                key="schema_match",
                name="Declared schema matches behaviour",
                cap=500,
                description=(
                    "No declared 'required' field is silently ignored; "
                    "no undeclared field is silently required."
                ),
            ),
            SubCheck(
                key="description_match",
                name="Description matches behaviour",
                cap=500,
                description="LLM judge: does each tool actually do what its `description` claims?",
            ),
        ),
    ),
)

TOTAL_CAP: int = sum(c.cap for c in CATEGORIES)
assert TOTAL_CAP == 10000, "Category caps must sum to exactly 10000."


def by_key(key: CategoryKey) -> Category:
    for c in CATEGORIES:
        if c.key == key:
            return c
    raise KeyError(f"Unknown category key: {key}")


def keys() -> tuple[CategoryKey, ...]:
    return tuple(c.key for c in CATEGORIES)
