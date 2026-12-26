# Project memory

Living notes for AI assistants and contributors. **Copilot:** when you verify something non-obvious about this project (a decision, an Időkép quirk, a pitfall), append it to the right section with evidence; add a dated line to the log for notable changes; delete entries that become outdated. Ask the maintainer before recording anything you could not verify.

## Decisions

- **Scraping, not an API.** Időkép has no public API. Requests send browser-like headers (`api.py`) because idokep.hu answered non-browser user agents inconsistently (403s, PR #163). Időkép shows ads and likely dislikes scraping: keep request volume low.
- **Polling cadence** (maintainer choice, 2026-12): current 15 min, hourly 30 min, daily 60 min (`const.py`). Időkép's own update cadence is unknown (maintainer guesses ~10 min).
- **Radar** (maintainer choice, 2026-12-25): `/radar/radar0.jpg` and `cdn.idokep.hu/radar/radar.mp4`, enabled by default, because every user downloads it for themselves. Both have `max-age=300` and are nationwide, so `radar.py` shares one cache between entries and downloads only while a camera is viewed. The MP4 (H.264, 12 s) is decoded once per download to JPEG frames at 5 fps; `stream` cannot loop a file. Downloads run in a shared task, because HA cancels a camera request after 10 s and whenever a viewer leaves; a killed ffmpeg must be drained with `communicate()`, `wait()` can hang. The camera pictures of both entities use the still image, so dashboards don't start ffmpeg.
- **Stale data limits:** hourly/alerts usable for 1 h, daily for 26 h after the last success; beyond that the data is dropped rather than shown stale. Alert/storm binary sensors become unavailable without fresh hourly data.
- **`selectolax==1.0.2`** replaced Beautiful Soup: HA's Scrape integration pins different `beautifulsoup4` versions per release (4.13.3 on 2026.10.x, 4.15.0 on 2026.12.2), so pinning bs4 conflicts. Selectolax parsed the saved pages in 0.8–1.8 ms instead of 26–45 ms with identical output. JustHTML was rejected (sanitizer removed needed attributes).
- **Legacy `switch.integration_switch` removed** (it only forced a refresh). Not called out in release notes, by maintainer decision.
- **Hungarian release notes from `Changelog:` lines** (2026-12-19): listing commit subjects gave English, internal entries in user-facing notes. Commits stay English, and user-facing changes carry a Hungarian `Changelog:` line, which also survives squash merges. Entries for the changes before this convention live in the commit "Generate Hungarian release notes from Changelog lines".
- **Repairs** use entry-specific issue IDs (`location_not_found_<entry_id>`) and are deleted in `async_remove_entry`, because `config_entry_id` in `async_create_issue` is not available in HA 2026.10.
- **Quality Scale:** `quality_scale.yaml` is a HACS self-assessment. Hassfest skips the Quality Scale check for custom integrations. An official tier needs Core submission (separate PyPI client library, home-assistant.io docs, brands under `core_integrations`). The brand icon currently lives under `custom_integrations/idokep`. `strict-typing` stays `todo` (payloads are `dict[str, Any]`).
- **GitHub Flow, no `dev`** (2026-12-19): `dev` was 100 commits behind `main` with nothing of its own, and feature/release PRs already went to `main`. Testing happens through beta pre-releases that HACS offers to users who enable beta versions.
- **Conventional Commits are enforced, not just documented** (maintainer decision, 2026-12-25): PR #183 was squash-merged without a type prefix because no file in the repository stated the rule. The checker script is shared by the `commit-msg` hook and CI. History before this date is not rewritten. PRs are rebased onto `main` and then squash-merged, never merged another way (maintainer decision, 2026-12-25), so branch commits do not show up on `main`. A squash title can still be altered at merge time; the workflow reports that only after the push to `main`.
- **Release commits live only on tags:** the workflow updates `manifest.json`, `pyproject.toml`, and `uv.lock` and tags the commit without pushing a branch, so betas don't touch feature branches and a protected `main` needs no bypass. Versions on `main` can lag behind; keep the project version aligned with at least the latest stable release's year and month. HA's loader accepts `YYYY.M.N-beta.K`; Python normalizes that beta version to `YYYY.M.NbK`.
- **The location is in the device name** ("Időkép Budapest", maintainer request, 2026-12-25), so new entity IDs are `<domain>.idokep_<location>_<entity>` instead of numbered. Home Assistant builds the IDs itself; don't set `suggested_object_id` on registry entities, it would override the user's own naming settings. Existing IDs are never renamed automatically, because Home Assistant does not update dashboards and automations; "Recreate entity IDs" on the device page yields the new format (prefixed with the area, if the device has one). Entity names must not repeat "Időkép". `geo_location` entities are not in the registry and set the prefix themselves.
- **Attribution is Hungarian** („Adatforrás: Időkép (https://www.idokep.hu/)”, `const.py`); `_attr_attribution` is not translatable.
- **Development dependencies use uv:** `pyproject.toml` contains the direct pins and `uv.lock` locks Linux and macOS dependencies. The local Home Assistant and the test plugin use HA 2026.10.4; update them together. Use Python 3.14.2 or newer in the 3.14 series.
- **Pillow override in the development lock** (2026-12-25): HA 2026.10.4 pins Pillow 12.3.0, which has known vulnerabilities, and the newest test plugin on PyPI (0.13.375) requires exactly that HA version. `override-dependencies` in `pyproject.toml` therefore raises only Pillow to 13; HA 2026.12 already requires it. This affects development and CI only, because the integration does not install or use Pillow. Don't override orjson for its advisories: 3.13.0, the latest release, is still affected.

## Időkép quirks

- Unknown locations return **Budapest with HTTP 200**; detect via the `<title>` location. Budapest districts have their own data, but only under `Budapest XI. ker` (Roman numeral, dot, `ker` without a dot, any case); `Budapest XI. kerület`, `Budapest 11. ker` and `Budapest XI ker` fall back to Budapest. `canonical_location` maps these spellings. Verified live for all 23 districts on 2026-12-23 (#182).
- `/30napos/` drops today's column during the day (observed 20:31 local), so the first column isn't always today (#172, PR #171).
- `/elorejelzes/` has detailed hourly cards plus a long-range table lower down; only the cards are used.
- Temperatures are integers. Hourly precipitation in mm is usually absent; rain-bar heights are pixels, not mm.
- Alert texts are Hungarian as shown on the site.
- Hourly wind (#154): the strength is only a word, the bearing is `--rotateAngle` in degrees and names the direction the wind blows from (190° = "déli"). The text is passed on unchanged as `wind_description`. Maintainer decision (2026-12-25): never convert the words to km/h, because the number would be a guess.
- The daily strip on `/idojaras/` covers 15 days and carries the same per-day warnings (`alertIcons/` lines in the popover) as `/30napos/`. Both pages drop today in the evening (`/idojaras/` still had it at 17:30 on 2026-12-18, but not at 19:19 on 2026-12-25), so the coordinator keeps today's warnings and precipitation until midnight. After a restart in the evening they are unknown.
- Responses may occasionally fail to decode; treated as communication errors (retry, keep stale data).

- Map observations (`/terkep/hu/idokep_data.json`, max-age 300): about 100 items of the last 70 minutes with coordinates. `id` changes with every observation, so entities follow `user`, which is never exposed. Icon codes 002 and 300 have no `forecastIcons` SVG (404); the map's own PNG is used. `animikon58` files are animation strips, not usable as pictures. The pages can't be embedded (`x-frame-options: sameorigin`). Időkép's own map page gets changes live over socket.io, so the file is polled every 5 min; items drop out after about 70 min, before the next hourly station report arrives.

## Pitfalls

- HACS beta testing: HACS 2 shows pre-releases only when the repository's „Pre-release” switch (diagnostic, disabled by default) is on. Installing a **branch** stores a commit hash as the installed version; HACS can't compare it with the latest tag and offers the stable release as an "update". Install the beta release tag instead. (Verified in HACS source and confirmed on 2026-12-19: HACS showed installed version `feature/idokep-robustness` and offered a release as an update. HACS also caches the release list, so a new pre-release appears only after its next refresh or a manual „Update information”.)
- Hassfest fails on URLs inside translation strings.
- pytest imports the parser in `conftest.py` before HA installs manifest requirements, so runtime parser deps must also be in the `pyproject.toml` development group.
- `UpdateFailedUnreachable` exists only from HA 2026.12; `coordinator.py` falls back to `UpdateFailed`.
- `voluptuous` schemas break mypy with `add_suggested_values_to_schema` on HA ≥ 2026.10; use `probatio`.
- A user-reported HA vs. idokep.hu value mismatch (2026-12-19) was not reproducible: parsers matched the live site; a stale cached forecast was the likely cause.

## Log

- 2026-12-25: Conventional Commits checked by a Git hook and a workflow; Dependabot and release commits use typed subjects; `CLAUDE.md` imports `AGENTS.md`.
- 2026-12-23: Budapest districts resolve to their own Időkép page instead of being treated as aliases of Budapest (#182); the config flow stores and shows the resolved name.
- 2026-12-20: The release workflow synchronizes the Python project version and uv lock with the tagged integration version.
- 2026-12-20: Moved development and CI dependencies to uv and a shared lockfile; devcontainer setup now installs the development and test tools.
- 2026-12-19: PR #173 (`feature/idokep-robustness`, opened against `dev`, to be retargeted to `main`): coordinator with per-page cadence, pure api/parser split, selectolax, Retry-After handling, location validation and Repairs, diagnostics allowlist, reconfigure flow, Hungarian docs, test suite ≥ 95 % coverage. Hassfest URL-in-translation fix.
- 2026-12-19: Copilot instruction files and this memory file added.
- 2026-12-19: `version-bump.yml` + old `release.yml` replaced by the manual „Kiadás” workflow and `scripts/next_version.py`; all actions SHA-pinned (previously `hacs/action@main` ran with `contents: write`); Dependabot Actions updates grouped weekly. The old `2026.12.0-beta.1` tag still carried manifest version `2026.7.1`.
