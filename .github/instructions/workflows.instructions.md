---
applyTo: ".github/workflows/*.yml"
---

# GitHub workflows

- Step `name:` values and echoed messages are Hungarian (user-visible on GitHub); job IDs and shell code stay English.
- Pin every action to a full commit SHA with a `# vX.Y.Z` comment (Dependabot updates them weekly as one grouped PR). Never use `@main` or a bare major tag.
- Pass `${{ }}` values to `run:` scripts through `env:`, not inline, to avoid shell injection.
- Python `3.14`; install with `uv sync --locked` and run Python tools with `uv run --locked`.
- `release.yml` is `workflow_dispatch` only, with a `beta`/`stable` channel; `stable` is refused outside `main`. It must keep running tests, Hassfest and HACS validation before tagging. Don't add automatic release triggers.
- Release tags must carry matching versions in `manifest.json` and `pyproject.toml` and a synchronized `uv.lock`. Use `uv version --no-sync`; Python normalizes beta versions to `YYYY.M.NbK`.
- Keep `permissions` minimal: top-level `{}` or `contents: read`; `contents: write` only on the release job.
