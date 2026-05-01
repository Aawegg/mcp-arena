"""ServerSpec parsing tests. Pure-Python, no live server needed."""

from __future__ import annotations

import pytest

from mcp_arena import McpArenaError
from mcp_arena.runner import ServerSpec


def test_npx_shorthand():
    spec = ServerSpec.from_string("npx:@modelcontextprotocol/server-everything")
    assert spec.command == "npx"
    assert "-y" in spec.args
    assert "@modelcontextprotocol/server-everything" in spec.args


def test_pip_shorthand():
    spec = ServerSpec.from_string("pip:my_module")
    assert spec.command == "python"
    assert spec.args == ["-m", "my_module"]


def test_unknown_shorthand_raises():
    with pytest.raises(McpArenaError):
        ServerSpec.from_string("https://not-a-spec.example")


def test_yaml_loading(tmp_path):
    p = tmp_path / "spec.yaml"
    p.write_text(
        """name: my-server
transport: stdio
command: /usr/bin/echo
args: ["hello"]
""",
        encoding="utf-8",
    )
    spec = ServerSpec.from_string(str(p))
    assert spec.name == "my-server"
    assert spec.command == "/usr/bin/echo"
    assert spec.args == ["hello"]
