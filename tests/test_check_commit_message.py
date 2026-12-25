"""Tests for the Conventional Commits checker."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "check_commit_message.py"
_SPEC = importlib.util.spec_from_file_location("check_commit_message", SCRIPT)
assert _SPEC is not None
assert _SPEC.loader is not None
check_commit_message = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_commit_message)


@pytest.mark.parametrize(
    ("subject", "valid"),
    [
        ("fix: resolve Budapest districts to their own Időkép page (#183)", True),
        ("feat(parser)!: drop index-based dates", True),
        ("chore(deps): bump colorlog from 6.10.1 to 6.12.0", True),
        ("Resolve Budapest districts to their own Időkép page (#183)", False),
        ("Merge pull request #177 from FabianGabor/branch", False),
        ("feature: add sensor", False),
        ("Fix: add sensor", False),
        ("fix:add sensor", False),
        ("fix: ", False),
        ("", False),
    ],
)
def test_is_conventional(subject: str, valid: bool) -> None:  # noqa: FBT001
    """Only typed subjects with a description are accepted."""
    assert check_commit_message.is_conventional(subject) is valid


@pytest.mark.parametrize(
    ("message", "code"),
    [
        ("# comment\n\nfix: handle rain\n\nBody\n", 0),
        ("Merge branch 'main' into feature\n", 0),
        ("Handle rain\n\nfix: not the subject\n", 1),
    ],
)
def test_hook_checks_message_file(tmp_path: Path, message: str, code: int) -> None:
    """The Git hook judges the first line that is not a comment."""
    path = tmp_path / "COMMIT_EDITMSG"
    path.write_text(message, encoding="utf-8")
    result = subprocess.run(  # noqa: S603
        [sys.executable, str(SCRIPT), "--file", str(path)],
        check=False,
        capture_output=True,
    )
    assert result.returncode == code
