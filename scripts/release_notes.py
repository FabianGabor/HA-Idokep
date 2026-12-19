"""
Build the Hungarian release notes for a GitHub release.

Only user-facing changes are listed: every commit message line of the form
``Changelog: <Hungarian sentence>`` between the previous stable tag and
``HEAD`` becomes one bullet. Commits without such a line (CI, tooling,
developer docs) are left out, so commit subjects can stay in English.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys

CHANGELOG_RE = re.compile(r"^\s*Changelog:\s*(\S.*?)\s*$", re.MULTILINE)
HACS_LINK = (
    "https://my.home-assistant.io/redirect/hacs_repository/"
    "?owner=FabianGabor&repository=HA-Idokep&category=integration"
)
NO_CHANGES = "- Nincs felhasználókat érintő változás."
BETA_NOTICE = (
    "> Ez előzetes (béta) kiadás tesztelésre. A HACS csak akkor ajánlja fel, "
    "ha az Időkép HACS-eszközén engedélyezed és bekapcsolod a „Pre-release” "
    "diagnosztikai kapcsolót. Ezt a kiadást válaszd, ne egy ágat: ágról "
    "telepítve a HACS nem tudja összevetni a verziókat, és frissítést ajánl."
)


def changelog_entries(messages: list[str]) -> list[str]:
    """Return unique ``Changelog:`` entries in the given commit order."""
    entries: list[str] = []
    for message in messages:
        for entry in CHANGELOG_RE.findall(message):
            if entry not in entries:
                entries.append(entry)
    return entries


def render(
    version: str,
    previous: str,
    entries: list[str],
    *,
    prerelease: bool,
    repository: str,
) -> str:
    """Return the Markdown body of the release."""
    lines = [f"## Újdonságok a v{version} verzióban", ""]
    if prerelease:
        lines += [BETA_NOTICE, ""]
    if previous:
        lines.append(f"### Változások a(z) {previous} verzió óta")
    else:
        lines.append("### Változások")
    lines.append("")
    lines += [f"- {entry}" for entry in entries] or [NO_CHANGES]
    lines += [
        "",
        "## Telepítés",
        "",
        "### HACS (ajánlott)",
        f"1. Add hozzá az Időkép tárolót a HACS-hoz: {HACS_LINK}",
        "2. Töltsd le a HACS-ban, és indítsd újra a Home Assistantot",
        (
            "3. Add hozzá az integrációt a Beállítások → Eszközök és szolgáltatások "
            "menüben"
        ),
        "",
        "### Kézi telepítés",
        f"1. Töltsd le az `idokep-{version}.zip` fájlt",
        (
            "2. Csomagold ki a `<config>/` mappába (a ZIP a `custom_components/idokep` "
            "könyvtárat tartalmazza)"
        ),
        "3. Indítsd újra a Home Assistantot",
    ]
    if previous:
        lines += [
            "",
            (
                "**Teljes változásnapló**: "
                f"https://github.com/{repository}/compare/{previous}...{version}"
            ),
        ]
    return "\n".join(lines) + "\n"


def commit_messages(previous: str) -> list[str]:
    """Return commit messages since ``previous`` (or all), oldest first."""
    revision = f"{previous}..HEAD" if previous else "HEAD"
    output = subprocess.run(
        ["git", "log", "--reverse", "--format=%B%x00", revision],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [message for message in output.split("\x00") if message.strip()]


def main() -> int:
    """Print the release notes to stdout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("--previous", default="")
    parser.add_argument("--prerelease", action="store_true")
    parser.add_argument("--repository", default="FabianGabor/HA-Idokep")
    args = parser.parse_args()

    entries = changelog_entries(commit_messages(args.previous))
    sys.stdout.write(
        render(
            args.version,
            args.previous,
            entries,
            prerelease=args.prerelease,
            repository=args.repository,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
