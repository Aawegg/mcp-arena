"""Pure-Python tests for the JSON-Schema input synthesizer.

We don't need a live MCP server to exercise this — the synth function is
deterministic and self-contained.
"""

from __future__ import annotations

from mcp_arena.tool_probe import (
    _looks_unprobeable,
    _synthesize_object,
    _synthesize_value,
)


def test_string_default():
    assert _synthesize_value({"type": "string"}) == "test_string"


def test_string_uri_format():
    assert _synthesize_value({"type": "string", "format": "uri"}).startswith("http")


def test_string_email_format():
    out = _synthesize_value({"type": "string", "format": "email"})
    assert "@" in out


def test_integer_with_minimum():
    assert _synthesize_value({"type": "integer", "minimum": 5}) == 5


def test_number_default_is_float():
    out = _synthesize_value({"type": "number"})
    assert isinstance(out, float)


def test_boolean():
    assert _synthesize_value({"type": "boolean"}) is True


def test_enum_picks_first():
    assert _synthesize_value({"enum": ["a", "b", "c"]}) == "a"


def test_const_wins():
    assert _synthesize_value({"type": "string", "const": "fixed"}) == "fixed"


def test_default_wins_over_type():
    assert _synthesize_value({"type": "integer", "default": 42}) == 42


def test_array_of_strings():
    out = _synthesize_value({"type": "array", "items": {"type": "string"}})
    assert out == ["test_string"]


def test_object_with_required_only():
    schema = {
        "type": "object",
        "properties": {
            "needed": {"type": "string"},
            "optional": {"type": "integer"},
        },
        "required": ["needed"],
    }
    out = _synthesize_object(schema)
    assert "needed" in out
    assert "optional" not in out


def test_anyof_picks_first():
    out = _synthesize_value({"anyOf": [{"type": "boolean"}, {"type": "string"}]})
    assert out is True


def test_unprobeable_detects_token_field():
    assert _looks_unprobeable(
        {"type": "object", "properties": {"github_token": {"type": "string"}}}
    )


def test_unprobeable_does_not_match_innocent_schema():
    assert not _looks_unprobeable(
        {"type": "object", "properties": {"name": {"type": "string"}}}
    )


def test_no_infinite_recursion_on_self_reference():
    schema = {"type": "object"}
    schema["properties"] = {"x": schema}
    schema["required"] = ["x"]
    out = _synthesize_object(schema)
    assert "x" in out
