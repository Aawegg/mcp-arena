"""Rubric integrity tests. These guard against silent score drift."""

from __future__ import annotations

from mcp_arena.rubric import CATEGORIES, TOTAL_CAP, by_key, keys


def test_total_cap_is_10000():
    assert TOTAL_CAP == 10000
    assert sum(c.cap for c in CATEGORIES) == 10000


def test_category_keys_unique():
    ks = [c.key for c in CATEGORIES]
    assert len(ks) == len(set(ks))


def test_category_caps_match_expected():
    expected = {
        "conformance": 2000,
        "tool_reliability": 3000,
        "agent_task": 3000,
        "hygiene": 1000,
        "honesty": 1000,
    }
    for c in CATEGORIES:
        assert c.cap == expected[c.key], f"cap drift for {c.key}"


def test_sub_checks_sum_to_category_cap():
    for c in CATEGORIES:
        if not c.sub_checks:
            continue
        assert sum(s.cap for s in c.sub_checks) == c.cap, (
            f"sub-check caps for {c.key} sum to {sum(s.cap for s in c.sub_checks)}, "
            f"expected {c.cap}"
        )


def test_by_key_round_trip():
    for k in keys():
        assert by_key(k).key == k


def test_unknown_key_raises():
    import pytest

    with pytest.raises(KeyError):
        by_key("not_a_real_category")  # type: ignore[arg-type]
