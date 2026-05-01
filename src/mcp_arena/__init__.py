"""mcp-arena: a reliability leaderboard for MCP servers.

Public API surface is intentionally tiny:

    from mcp_arena import bench, ScoreCard, McpArenaError

The full-power entrypoint is the CLI (`mcp-arena bench <spec>`) which
orchestrates spawn -> probe -> score -> report and writes artefacts.
"""

from __future__ import annotations


class McpArenaError(RuntimeError):
    """Base class for arena-side errors. Distinct from upstream MCP errors so
    we can tell tooling failures apart from server-under-test failures."""


__all__ = ["McpArenaError"]
