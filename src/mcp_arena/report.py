"""Render a ScoreCard to JSON and human-friendly markdown."""

from __future__ import annotations

import json
from pathlib import Path

from mcp_arena.scoring import ScoreCard


def to_markdown(card: ScoreCard) -> str:
    lines: list[str] = []
    lines.append(f"# mcp-arena scorecard: `{card.server_name}`")
    lines.append("")
    lines.append(
        f"**Score:** **{card.total} / {card.available}** "
        f"(rubric cap: {card.cap})"
    )
    lines.append(f"**Tools probed:** {card.tool_success}/{card.tool_probed} succeeded "
                 f"({card.tool_unprobeable} unprobeable)")
    lines.append(f"**p95 latency:** {card.p95_latency_ms} ms")
    lines.append(f"**Generated:** {card.generated_at}")
    lines.append(f"**Model:** `{card.model}`  ·  **arena:** `{card.arena_version}`")
    lines.append("")
    lines.append("## Categories")
    lines.append("")
    lines.append("| Category | Score | Status |")
    lines.append("|---|---:|---|")
    for cat in card.per_category:
        status = "skipped (Day-2)" if cat.skipped else "ran"
        lines.append(f"| {cat.name} | {cat.score} / {cat.cap} | {status} |")
    lines.append("")
    for cat in card.per_category:
        lines.append(f"### {cat.name} — {cat.score} / {cat.cap}")
        lines.append("")
        if cat.skipped:
            lines.append("_Skipped in v0._")
            lines.append("")
            continue
        for note in cat.notes:
            lines.append(f"- {note}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write(card: ScoreCard, *, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{card.server_name}.score.json"
    md_path = out_dir / f"{card.server_name}.scorecard.md"
    json_path.write_text(
        json.dumps(card.model_dump(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    md_path.write_text(to_markdown(card), encoding="utf-8")
    return json_path, md_path
