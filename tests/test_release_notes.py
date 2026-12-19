"""Tests for the Hungarian release notes generator."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "release_notes", Path(__file__).parents[1] / "scripts" / "release_notes.py"
)
assert _SPEC is not None
assert _SPEC.loader is not None
release_notes = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(release_notes)


def test_only_changelog_lines_are_listed_once() -> None:
    """Internal commits are skipped and repeated entries are deduplicated."""
    messages = [
        "Add Copilot instructions\n\nCo-authored-by: Copilot <x@y>",
        (
            "Fix parser\n\nDetails.\n\nChangelog: Pontosabb előrejelzés.\n"
            "Co-authored-by: Copilot <x@y>"
        ),
        (
            "Squash\n\n* Fix parser\n\nChangelog:   Pontosabb előrejelzés.  \n"
            "Changelog: Új szenzor."
        ),
        "Mention Changelog: inline only",
    ]
    assert release_notes.changelog_entries(messages) == [
        "Pontosabb előrejelzés.",
        "Új szenzor.",
    ]


def test_render_beta_without_user_facing_changes() -> None:
    """A beta explains the HACS switch and says when nothing changed for users."""
    body = release_notes.render(
        "2026.12.0-beta.3",
        "2026.7.1",
        [],
        prerelease=True,
        repository="owner/repo",
    )
    assert "„Pre-release”" in body
    assert "### Változások a(z) 2026.7.1 verzió óta\n\n" in body
    assert release_notes.NO_CHANGES in body
    assert "compare/2026.7.1...2026.12.0-beta.3" in body


def test_render_first_stable_release() -> None:
    """Without a previous tag there is no compare link and no beta notice."""
    body = release_notes.render(
        "2026.12.0", "", ["Új szenzor."], prerelease=False, repository="owner/repo"
    )
    assert "- Új szenzor.\n" in body
    assert "Pre-release" not in body
    assert "compare/" not in body
