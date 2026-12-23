---
applyTo: "custom_components/idokep/parser.py"
---

# HTML parser

- Pure functions, no Home Assistant imports; called from the executor. Parse each page once via `_document()` (strips `script`/`style`).
- Interpret dates/times in `BUDAPEST_TZ`, regardless of the HA timezone. Derive "now" from the `now` argument via `_local_now`, never from the clock directly.
- Daily dates come from the page: the `dfIconAlert a.interact` `title` date, then the `span.dfDayNum` day (nearest month), and only then the column index. Időkép drops today from `/30napos/` during the day (#172), so index-based dates shift the whole forecast.
- Hourly: read only `div.wide-hourly-forecast-card` (the detailed "Órás előrejelzés" cards, not the long-range table lower on the page); advance the date when the hour wraps past midnight.
- Missing optional values → `None`. Missing required structure (current temperature, `<title>` location, no hourly/daily items) → `IdokepParseError`.
- `location_name` comes from `<title>` ("<Hely> időjárás"). Időkép returns Budapest with HTTP 200 for unknown places, so keep `location_matches` strict: Budapest districts are separate places served only under `Budapest XI. ker`, which `canonical_location` produces from other spellings.
- Unknown condition text logs one warning and maps to `None`. Add new texts to `CONDITION_MAP` lowercase and single-spaced.
