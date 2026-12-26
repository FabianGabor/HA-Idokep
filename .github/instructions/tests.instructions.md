---
applyTo: "tests/**/*.py,tests/cards/*.js"
---

# Tests

- Framework: `pytest-homeassistant-custom-component` (pinned in `pyproject.toml`; it pins the HA version), `asyncio_mode = "auto"`.
- Every test runs at frozen time `2026-12-18T16:30:00+00:00` (`conftest.FROZEN_TIME`), when `tests/fixtures/*_budapest.html` were captured. Date expectations depend on it.
- Never hit idokep.hu. Use `mock_get_page` and mutate the `pages` fixture per test (a `str` is served, an `Exception` is raised).
- Use `config_entry` / `setup_integration` from `conftest.py` and `tests.helpers.entity_id()` to find entities by description key.
- For parser edge cases (rollover, missing nodes) prefer small inline HTML in `test_parser.py`. Replace saved fixtures only when Időkép's real markup changed, and update all expectations.
- Coverage must stay ≥ 95 % (`pyproject.toml`); keep `config_flow.py` at 100 %.
- The dashboard cards are tested with Node's own runner in `tests/cards/`, on the small stand-in for the browser in `dom.js`; there are no npm packages. Check layout changes in a real Home Assistant too (light, dark, narrow).
- Test only behaviour you change or fix; don't test constants or HA itself.
