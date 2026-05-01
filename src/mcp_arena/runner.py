"""Spawn an MCP server and connect to it as a client.

For v0 we support stdio-transport servers only. The MCP spec also defines
HTTP+SSE and HTTP-streaming transports; those land alongside the registry
crawler.

Server specs come in three forms, in increasing order of expressiveness:

1. Shorthand npx: `"npx:@modelcontextprotocol/server-everything"`
2. Shorthand pip: `"pip:some_mcp_package"` (assumes a `python -m` entry point)
3. YAML file path: any path ending in `.yaml`/`.yml`. See servers/reference.yaml
   for the canonical schema.

The yaml schema is:

    name: server-everything
    transport: stdio
    command: npx
    args: ["-y", "@modelcontextprotocol/server-everything"]
    env: {}            # optional
    description: ...   # optional human-readable
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import yaml
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import BaseModel, Field

from mcp_arena import McpArenaError


class ServerSpec(BaseModel):
    """How to launch an MCP server."""

    name: str
    transport: str = "stdio"
    command: str
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    description: str | None = None

    @classmethod
    def from_string(cls, raw: str) -> ServerSpec:
        if raw.endswith((".yaml", ".yml")) and Path(raw).is_file():
            data = yaml.safe_load(Path(raw).read_text(encoding="utf-8"))
            return cls.model_validate(data)
        if raw.startswith("npx:"):
            pkg = raw[len("npx:"):]
            return cls(
                name=pkg,
                command="npx",
                args=["-y", pkg],
            )
        if raw.startswith("pip:"):
            pkg = raw[len("pip:"):]
            return cls(
                name=pkg,
                command="python",
                args=["-m", pkg],
            )
        raise McpArenaError(
            f"Could not parse server spec: {raw!r}. "
            "Use a YAML path, 'npx:<pkg>', or 'pip:<module>'."
        )


@asynccontextmanager
async def connect(spec: ServerSpec) -> AsyncIterator[ClientSession]:
    """Spawn the server, run an MCP client session against it, then tear down.

    The async context manager pattern ensures we always close the transport,
    even if a probe raises. Hygiene depends on it.
    """
    if spec.transport != "stdio":
        raise McpArenaError(
            f"Transport {spec.transport!r} not yet supported; stdio only in v0."
        )

    merged_env = {**os.environ, **spec.env}
    params = StdioServerParameters(
        command=spec.command,
        args=spec.args,
        env=merged_env,
    )

    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        yield session
