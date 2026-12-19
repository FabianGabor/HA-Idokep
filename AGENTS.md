# AGENTS.md

Időkép weather integration for Home Assistant (HACS custom integration, domain `idokep`). It scrapes idokep.hu HTML for Hungarian locations.

- Full instructions: [.github/copilot-instructions.md](.github/copilot-instructions.md). Scoped rules: [.github/instructions/](.github/instructions/). Decisions and quirks: [.github/project-memory.md](.github/project-memory.md).
- Setup: `python -m pip install -r test-requirements.txt` (Python 3.14).
- Check before committing:
  - `ruff check .` and `ruff format --check .`
  - `mypy custom_components/idokep --strict --ignore-missing-imports`
  - `python -m pytest --cov=custom_components.idokep --cov-report=term-missing` (≥ 95 % coverage)
- User-facing text (UI, translations, user docs) is Hungarian, with English fallback in `custom_components/idokep/translations/en.json`. Code, comments, logs and commit messages are English; user-visible changes add a Hungarian `Changelog:` line to the commit body for the release notes.
- Never change entity unique IDs, entity IDs or config entry data without a migration. Never block the event loop; parsing runs in the executor. Tests never hit the network.
- GitHub Flow: PRs into `main`. Releases only via the manual „Kiadás” workflow; never edit the manifest `version` by hand.
