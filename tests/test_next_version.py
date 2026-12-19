"""Tests for the release version calculator."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "next_version", Path(__file__).parents[1] / "scripts" / "next_version.py"
)
assert _SPEC is not None
assert _SPEC.loader is not None
next_version = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(next_version)

TAGS = ["2026.1.9", "2026.1.10", "2026.7.0", "2026.7.1", "2026.12.0-beta.1"]


@pytest.mark.parametrize(
    ("tags", "year", "month", "channel", "expected"),
    [
        (TAGS, 2026, 12, "stable", "2026.12.0"),
        (TAGS, 2026, 12, "beta", "2026.12.0-beta.2"),
        (TAGS, 2026, 7, "stable", "2026.7.2"),
        (TAGS, 2026, 7, "beta", "2026.7.2-beta.1"),
        (TAGS, 2026, 1, "stable", "2026.1.11"),
        ([*TAGS, "2026.12.0"], 2026, 12, "beta", "2026.12.1-beta.1"),
        (TAGS, 2027, 1, "stable", "2027.1.0"),
        (["v1.0.0", "foo"], 2027, 1, "beta", "2027.1.0-beta.1"),
    ],
)
def test_next_version(
    tags: list[str], year: int, month: int, channel: str, expected: str
) -> None:
    """The release number restarts each month and betas precede the next stable."""
    assert next_version.next_version(tags, year, month, channel) == expected


def test_previous_stable_ignores_betas_and_sorts_numerically() -> None:
    """The changelog base is the highest stable tag, not the latest beta."""
    assert next_version.previous_stable(TAGS) == "2026.7.1"
    assert next_version.previous_stable(["2026.12.0-beta.1"]) == ""
