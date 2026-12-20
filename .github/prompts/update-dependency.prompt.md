---
description: "Update the pinned HTML parser or test dependencies safely"
agent: agent
---

Update `${input:package:selectolax}` to `${input:version}`.

1. Check the PyPI release: public source tag, build provenance/attestations, wheels for Python 3.14 on Linux x86-64 and ARM64 (glibc and musl), license.
2. Update the pin in both `custom_components/idokep/manifest.json` (`requirements`) and `pyproject.toml` when it is a runtime dependency; they must match. Run `uv lock` and commit the updated `uv.lock`.
3. Don't add or pin packages that Home Assistant itself pins (e.g. `beautifulsoup4` via the Scrape integration); that causes install conflicts.
4. Run the full check from `.github/copilot-instructions.md` and confirm parser output is unchanged on all fixtures.
5. Note that the change must install on the minimum HA in `hacs.json` and on current stable; list what you could not verify.
