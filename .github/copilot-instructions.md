# Copilot instructions: Időkép Home Assistant integration

HACS custom integration (`domain: idokep`) that scrapes public weather pages from https://www.idokep.hu for Hungarian settlements; the alert level per type, the hourly wind speed and the weather stations come from the JSON API of Időkép's Android app. No credentials. Read [project-memory.md](project-memory.md) before non-trivial changes; it holds decisions, Időkép quirks and the change log.

## Architecture (`custom_components/idokep/`)

- `api.py`: pure async HTTP client, no HA imports. Uses the HA shared `aiohttp` session, browser-like headers, 20 s timeout, maps 429/`Retry-After`, timeouts, HTTP and decode errors to `IdokepApiClient*Error`.
- `parser.py`: pure, synchronous `selectolax.lexbor` parsers (`parse_current`, `parse_hourly`, `parse_daily`) and JSON parsers for the API and the map, no HA imports. Run them only via `hass.async_add_executor_job`. Holds `CONDITION_MAP` (Hungarian text → HA condition), `ALERT_TYPE_MAP`, location normalization/matching.
- `coordinator.py`: one `DataUpdateCoordinator` per config entry. Fetches `/idojaras` every 15 min (required), `/elorejelzes` (hourly + alerts) every 30 min, `/30napos` every 60 min, and the API's `current_weather` (alert level per type) every 15 min and `weather` (hourly wind speed) every 30 min; intervals live in `const.py`. Failed forecast sections keep cached data for at most 1 h (hourly, API) / 26 h (daily). Raises translated `UpdateFailed`; creates a Repairs issue when Időkép serves a different location.
- `weather.py`, `sensor.py`, `binary_sensor.py`: `CoordinatorEntity` subclasses via `entity.py`, `EntityDescription` + `value_fn`, `has_entity_name`, `translation_key`, `PARALLEL_UPDATES = 0`.
- `camera.py`, `radar.py`: nationwide radar image and video, downloaded on demand (at most every 5 min) and shared by all entries; the video is decoded with the `ffmpeg` integration's binary.
- `observations.py`, `geo_location.py`: observations of the Időkép map, polled every 5 min by one coordinator shared by all entries; each entry shows those in its own area (options flow, default 80 km around the home).
- `stations.py`: private weather stations, each a config subentry (`{"user": ...}` and an optional `priority`, unique ID = station ID) with its own coordinator, polled every 10 min. Entity unique IDs are `{subentry_id}_{description.key}`. The `measured_*` sensors of the location use the first station with a fresh value.
- `config_flow.py`: user + reconfigure steps and the subentry flow for stations; validates by fetching and parsing the current page. Schemas use `probatio`, not `voluptuous`.
- `data.py`: `type IdokepConfigEntry = ConfigEntry[IdokepData]`; use `entry.runtime_data`, never `hass.data[DOMAIN]`.
- `cards.py`, `www/`: dashboard cards (plain ES modules, no build step or packages). `async_setup` serves `www/` under a content hash and loads `idokep-cards.js` with `add_extra_js_url`. `card.js` holds the base class, the other modules one card each; `location.js` finds entities by device and `translation_key`, never by entity ID. Visual editors are `getConfigForm` schemas. Card texts are in `www/i18n.js`, because Hassfest allows no own categories in `translations/`.
- `diagnostics.py`: explicit allowlist. Never add the location, URLs or raw HTML.
- `quality_scale.yaml`: local HACS self-assessment only; do not claim an official Quality Scale tier.

## Commands

Python 3.14.2 or newer in the 3.14 series (CI). Install uv, then run `uv sync --locked` (`make install`). Run what CI runs before committing:

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy custom_components/idokep --strict --ignore-missing-imports
uv run --locked python -m pytest --cov=custom_components.idokep --cov-report=term-missing
node --test tests/cards/*.test.js
```

`make all` runs the same (lint, typecheck, coverage, card tests; fails below 95 %). The lock targets Linux and macOS; on Windows use WSL or the devcontainer. `make` and `scripts/{setup,lint,develop}` are bash; `scripts/develop` starts a local HA with `config/configuration.yaml`. After changing dependencies, run `uv lock` and commit `uv.lock`.

CI: `ci.yml` (lint, mypy, pytest and card tests on every PR), `validate.yml` (Hassfest + HACS on PRs to `dev` and `main`, nightly). Releases: `release.yml` („Kiadás”), called by `ci.yml` after a push to `dev` or `main`, or started by hand.

## Language rule

- **User-facing text is Hungarian**: UI and config-flow strings, entity/state/attribute names, Repairs, exception messages, user docs (`README.md`, `WEATHER_ALERTS.md`), issue templates, GitHub workflow step names. `custom_components/idokep/translations/hu.json` is primary; `custom_components/idokep/translations/en.json` is the fallback and must have the same keys. The same goes for the two languages in `www/i18n.js`.
- **Developer-facing text is English**: code, identifiers, comments, docstrings, log messages, commit messages, and these Copilot files.
- Repo deviation (maintainer decision): `CONTRIBUTING.md` is in Hungarian.
- Write natural Hungarian with correct accents (ő, ű) and standard meteorological terms (e.g. *zivatar*, *ónos eső*, *csapadék*, *figyelmeztetés*); no literal machine translation.

## Hard rules

- Never change entity `unique_id` formats (`{entry_id}_{description.key}`, weather `weather_unique_id()`), default entity IDs, config entry data (`{"location": ...}`), station subentry data or `VERSION = 1` without an `async_migrate_entry` plan.
- No blocking I/O or parsing in the event loop. No new `aiohttp.ClientSession`; use `async_get_clientsession(hass)`.
- Keep `api.py` and `parser.py` free of Home Assistant imports.
- Do not poll more often than the intervals above; Időkép shows ads and dislikes scraping.
- Parser failures must raise `IdokepParseError` or degrade to `None`, never publish wrong data (wrong day, wrong location).
- Keep `selectolax` pinned identically in `manifest.json` `requirements` and the `pyproject.toml` development group; pytest imports the parser before HA installs manifest requirements.
- Minimum HA is `hacs.json` `homeassistant` (2026.10.0). Code must run there and on current stable; guard newer APIs (see `UpdateFailedUnreachable` fallback in `coordinator.py`).
- Logs: lazy `%s` formatting, warn once on failure, info once on recovery; no per-cycle INFO.
- Python 3.14 syntax such as `except TypeError, ValueError:` (PEP 758) is intentional and produced by Ruff; do not "fix" it.

## Git

- `dev` collects the work, `main` holds only stable releases. Start short-lived branches from `dev` and open every PR into `dev`, urgent fixes too. `main` takes PRs only from `dev`; the „Conventional Commits” check refuses others. Retarget a Dependabot security PR to `dev`, because GitHub always opens those against the default branch, `main`.
- **Merging `dev` into `main` publishes a stable release: do it only with the maintainer's explicit approval of that release.**
- Releases are automatic after CI passes: a push to `dev` becomes a beta (GitHub pre-release), a push to `main` a stable release. Start the „Kiadás” workflow by hand only for a `beta` of another branch or to repeat a failed release; `stable` works only from `main`. `scripts/next_version.py` derives `YYYY.M.N` (month unpadded, Budapest time, `N` restarts monthly) or `YYYY.M.N-beta.K` from existing tags. The workflow updates `manifest.json`, `pyproject.toml`, and `uv.lock` in a release commit reachable only through the tag. Python normalizes beta versions to `YYYY.M.NbK`. Never edit the manifest version by hand; on `main` it is not authoritative. When maintaining release metadata, check the latest stable GitHub release and keep the development branch's `pyproject.toml` version aligned with at least its `YYYY.M`, using `uv version --no-sync` to update the lockfile too.
- **Conventional Commits are mandatory** for every commit subject, PR title and squash commit title: `type(optional-scope): description`, with type `build`, `chore`, `ci`, `docs`, `feat`, `fix`, `perf`, `refactor`, `revert`, `style` or `test`; `!` marks a breaking change. `scripts/check_commit_message.py` checks this in the `commit-msg` hook (enable it with `git config core.hooksPath .githooks`) and in the „Conventional Commits” workflow.
- Before merging, check that the title is valid and the „Conventional Commits” check is green. Into `dev`: bring the branch up to date with `dev` (rebase your own branch), then squash-merge, so each PR is one commit. `dev` into `main`: always a merge commit, never squash, otherwise the two histories diverge and the next PR lists the old commits again. Both commit titles must be the PR title plus ` (#<number>)`; never pass a different one. Title the `dev` → `main` PR for example `chore(release): <Hungarian summary>`. Never bypass the hook with `--no-verify`.
- Commit messages: English, imperative, one logical change per commit. For a change users notice, add one line `Changelog: <Hungarian sentence for users>` to the body (several lines are allowed). `scripts/release_notes.py` lists only these lines in the Hungarian release notes. Leave it out for CI, tooling, tests and developer docs.
