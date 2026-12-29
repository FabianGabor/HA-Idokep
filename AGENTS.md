# AGENTS.md

Időkép weather integration for Home Assistant (HACS custom integration, domain `idokep`). It scrapes idokep.hu HTML for Hungarian locations.

- Full instructions: [.github/copilot-instructions.md](.github/copilot-instructions.md). Scoped rules: [.github/instructions/](.github/instructions/). Decisions and quirks: [.github/project-memory.md](.github/project-memory.md).
- Setup: install uv and run `uv sync --locked` (Python 3.14.2 or newer in the 3.14 series; Linux, macOS, WSL or the devcontainer).
- Check before committing:
  - `uv run --locked ruff check .` and `uv run --locked ruff format --check .`
  - `uv run --locked mypy custom_components/idokep --strict --ignore-missing-imports`
  - `uv run --locked python -m pytest --cov=custom_components.idokep --cov-report=term-missing` (≥ 95 % coverage)
- User-facing text (UI, translations, user docs) is Hungarian, with English fallback in `custom_components/idokep/translations/en.json`. Code, comments, logs and commit messages are English; user-visible changes add a Hungarian `Changelog:` line to the commit body for the release notes.
- **Conventional Commits are mandatory** for commit subjects, PR titles and squash commit titles (`fix: ...`, `feat: ...`, `chore: ...`). Run `git config core.hooksPath .githooks` once per clone to enable the check, and read the Git section of the full instructions before committing or merging. Rebase your branch onto `dev`, then squash-merge it into `dev`.
- The successor is [ha-idokep-hu](https://github.com/FabianGabor/ha-idokep-hu) (domain `idokep_hu`); new features go there. It recognises this integration by the manifest `documentation` URL, the entry data and the unique IDs, so never change them.
- Never change entity unique IDs, entity IDs or config entry data without a migration. Never block the event loop; parsing runs in the executor. Tests never hit the network.
- Branches: start from `dev` and open PRs into `dev`, urgent fixes too. Merging into `dev` publishes nothing. **Merging `dev` into `beta` publishes a beta of everything collected; merging `beta` into `main` publishes a stable release** (both merge commits, never squash), so do the first only when the maintainer wants a beta, and the second only with their explicit approval of that release. Never edit the manifest `version` by hand. Keep the `pyproject.toml` development version aligned with at least the latest stable release's `YYYY.M`; use `uv version --no-sync` to update it and `uv.lock` together. Tagged releases update both automatically.
