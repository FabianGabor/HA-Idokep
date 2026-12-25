"""
Check that commit messages and pull request titles follow Conventional Commits.

The first line must look like ``type(scope)!: description``; scope and ``!`` are
optional. Used by the ``commit-msg`` Git hook and the Conventional Commits
workflow, so it must stay free of third-party imports.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

TYPES = (
    "build",
    "chore",
    "ci",
    "docs",
    "feat",
    "fix",
    "perf",
    "refactor",
    "revert",
    "style",
    "test",
)
SUBJECT_RE = re.compile(rf"^(?:{'|'.join(TYPES)})(?:\([a-z0-9][a-z0-9._/-]*\))?!?: \S")
MERGE_RE = re.compile(r"^Merge (?:branch|remote-tracking branch|commit|tag) ")


def is_conventional(subject: str) -> bool:
    """Return whether a commit subject or pull request title is valid."""
    return SUBJECT_RE.match(subject) is not None


def message_subject(message: str) -> str:
    """Return the first line of a commit message that is not a Git comment."""
    for line in message.splitlines():
        if line.strip() and not line.startswith("#"):
            return line
    return ""


def commit_subjects(revision_range: str, *, first_parent: bool) -> list[str]:
    """
    Return the subjects to check in a revision range.

    A pull request's own merge commits are skipped, because Git writes them when
    ``main`` is merged into the branch. On ``main`` (first parent) every commit
    counts.
    """
    mode = "--first-parent" if first_parent else "--no-merges"
    return subprocess.run(
        ["git", "log", mode, "--format=%s", revision_range, "--"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.splitlines()


def main() -> int:
    """Check the requested subjects and report every invalid one."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, help="Commit message file (Git hook)")
    parser.add_argument("--title", help="Pull request title")
    parser.add_argument("--range", dest="revision_range", help="Git revision range")
    parser.add_argument("--first-parent", action="store_true")
    args = parser.parse_args()

    subjects: list[str] = []
    if args.file is not None:
        subject = message_subject(args.file.read_text(encoding="utf-8"))
        # Git aborts on an empty message itself and writes local merge subjects.
        if subject and not MERGE_RE.match(subject):
            subjects.append(subject)
    if args.title is not None:
        subjects.append(args.title)
    if args.revision_range is not None:
        subjects += commit_subjects(args.revision_range, first_parent=args.first_parent)

    invalid = [subject for subject in subjects if not is_conventional(subject)]
    for subject in invalid:
        print(f"Not a Conventional Commits subject: {subject!r}", file=sys.stderr)
    if invalid:
        print(
            "Expected: type(optional-scope): description, "
            "e.g. 'fix: handle missing rain data'\n"
            f"Types: {', '.join(TYPES)}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
