---
description: "Map a new Időkép weather condition text to a Home Assistant condition"
agent: agent
---

Add the Időkép condition text `${input:text:e.g. porvihar}` (reported via the "Unknown Időkép weather condition" log warning).

1. Pick the HA weather condition that fits the meteorology (valid keys: `clear-night`, `cloudy`, `exceptional`, `fog`, `hail`, `lightning`, `lightning-rainy`, `partlycloudy`, `pouring`, `rainy`, `snowy`, `snowy-rainy`, `sunny`, `windy`, `windy-variant`). State your reasoning briefly.
2. Add it to `CONDITION_MAP` in `custom_components/idokep/parser.py`, lowercase and single-spaced, next to related entries.
3. If the target condition is new to `CONDITIONS`, add its state label to `entity.sensor.condition.state` in both `custom_components/idokep/translations/hu.json` and `custom_components/idokep/translations/en.json`.
4. Add a case to the `test_map_condition` parametrization in `tests/test_parser.py`.
5. Run ruff, mypy and pytest as in `.github/copilot-instructions.md`.
