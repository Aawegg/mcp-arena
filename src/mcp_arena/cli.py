"""Command-line interface.

    mcp-arena bench <spec>            # bench one server, write scorecard
    mcp-arena rubric                  # print the canonical rubric

`<spec>` is one of:
    - a path to a YAML file in servers/  (e.g. servers/reference.yaml)
    - npx:<package>                     (e.g. npx:@modelcontextprotocol/server-everything)
    - pip:<module>                      (e.g. pip:my_mcp_server)
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from mcp_arena import McpArenaError
from mcp_arena.conformance import probe as probe_conformance
from mcp_arena.honesty import evaluate as evaluate_honesty
from mcp_arena.hygiene import evaluate as evaluate_hygiene
from mcp_arena.report import to_markdown
from mcp_arena.report import write as write_report
from mcp_arena.rubric import CATEGORIES, TOTAL_CAP
from mcp_arena.runner import ServerSpec, connect
from mcp_arena.scoring import build as build_scorecard
from mcp_arena.tool_probe import probe as probe_tools

console = Console()


@click.group()
def main() -> None:
    """mcp-arena: benchmark MCP servers."""


@main.command()
def rubric() -> None:
    """Print the canonical rubric."""
    table = Table(title=f"mcp-arena rubric (total cap: {TOTAL_CAP})")
    table.add_column("Category", style="bold")
    table.add_column("Cap", justify="right")
    table.add_column("Sub-checks")
    for cat in CATEGORIES:
        if cat.sub_checks:
            subs = "\n".join(f"  - {s.name} ({s.cap})" for s in cat.sub_checks)
        else:
            subs = "  - (proportional, no fixed sub-caps)"
        table.add_row(cat.name, str(cat.cap), subs)
    console.print(table)


@main.command()
@click.argument("spec_arg")
@click.option(
    "--out",
    type=click.Path(file_okay=False, path_type=Path),
    default=Path("benchmarks/runs"),
    show_default=True,
    help="Directory to write the scorecard into.",
)
def bench(spec_arg: str, out: Path) -> None:
    """Benchmark one MCP server."""
    spec = ServerSpec.from_string(spec_arg)
    console.print(
        f"[bold]benchmarking[/bold] {spec.name} "
        f"(transport={spec.transport}, command={spec.command} {' '.join(spec.args)})"
    )

    card = asyncio.run(_run_bench(spec))

    json_path, md_path = write_report(card, out_dir=out)

    console.print()
    console.print(to_markdown(card))
    console.print(
        f"[green]wrote[/green] {json_path}\n[green]wrote[/green] {md_path}"
    )

    headline = f"{card.total} / {card.available}"
    console.print(f"\n[bold magenta]score:[/bold magenta] {headline}")


async def _run_bench(spec):
    model = os.environ.get("MCP_ARENA_MODEL", "gemini-3.1-pro-preview")
    try:
        async with connect(spec) as session:
            conformance = await probe_conformance(session)
            tool_result = await probe_tools(session, conformance.declared_tools)
            honesty = await evaluate_honesty(
                session, conformance.declared_tools, tool_result.outcomes
            )
        clean_exit = True
    except McpArenaError:
        raise
    except Exception as exc:  # noqa: BLE001
        click.echo(f"runner exited dirty: {exc}", err=True)
        raise

    saw_unstructured_error = any(
        o.status == "crash" for o in tool_result.outcomes
    )
    hygiene = evaluate_hygiene(
        tool_result,
        clean_exit=clean_exit,
        saw_unstructured_error=saw_unstructured_error,
    )

    return build_scorecard(
        server_name=spec.name.replace("/", "_").replace("@", ""),
        server_command=f"{spec.command} {' '.join(spec.args)}".strip(),
        model=model,
        conformance=conformance,
        tool_reliability=tool_result,
        hygiene=hygiene,
        honesty=honesty,
    )


if __name__ == "__main__":
    main()
