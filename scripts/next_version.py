"""
Compute the next release version from existing git tags.

Versions are ``YYYY.M.N`` (month not zero-padded, ``N`` restarts at 0 every
month); betas are ``YYYY.M.N-beta.K`` for the upcoming stable ``YYYY.M.N``.
Prints ``key=value`` lines suitable for ``$GITHUB_OUTPUT``.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

TAG_RE = re.compile(r"^(\d{4})\.(\d{1,2})\.(\d+)(?:-beta\.(\d+))?$")
TIMEZONE = ZoneInfo("Europe/Budapest")


def _stable_key(tag: str) -> tuple[int, int, int] | None:
    match = TAG_RE.match(tag)
    if match is None or match.group(4) is not None:
        return None
    year, month, number = (int(group) for group in match.groups()[:3])
    return year, month, number


def next_version(tags: list[str], year: int, month: int, channel: str) -> str:
    """Return the next stable or beta version for the given month."""
    numbers = [
        key[2] for tag in tags if (key := _stable_key(tag)) and key[:2] == (year, month)
    ]
    stable = f"{year}.{month}.{max(numbers) + 1 if numbers else 0}"
    if channel == "stable":
        return stable

    betas = [
        int(match.group(4))
        for tag in tags
        if (match := TAG_RE.match(tag))
        and match.group(4) is not None
        and tag.startswith(f"{stable}-beta.")
    ]
    return f"{stable}-beta.{max(betas) + 1 if betas else 1}"


def previous_stable(tags: list[str]) -> str:
    """Return the highest stable tag, or an empty string if there is none."""
    stable = [(key, tag) for tag in tags if (key := _stable_key(tag))]
    return max(stable)[1] if stable else ""


def main() -> int:
    """Print the next version for the requested channel."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channel", choices=["stable", "beta"])
    parser.add_argument("--date", help="Override the release month (YYYY-MM)")
    args = parser.parse_args()

    if args.date:
        year, month = (int(part) for part in args.date.split("-"))
    else:
        now = datetime.now(TIMEZONE)
        year, month = now.year, now.month

    tags = subprocess.run(
        ["git", "tag", "--list"], check=True, capture_output=True, text=True
    ).stdout.split()

    version = next_version(tags, year, month, args.channel)
    if version in tags:
        print(f"A(z) {version} címke már létezik.", file=sys.stderr)
        return 1

    print(f"version={version}")
    print(f"previous={previous_stable(tags)}")
    print(f"prerelease={'true' if args.channel == 'beta' else 'false'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
