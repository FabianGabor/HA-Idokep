---
description: "Diagnose and fix parsing after Időkép changed its page markup"
agent: agent
---

Időkép changed its HTML and parsing is broken or wrong. Location (default Budapest): ${input:location:Budapest}

1. Reproduce: fetch `https://www.idokep.hu/idojaras/<location>`, `/elorejelzes/<location>` and `/30napos/<location>` once each with the browser-like headers from `custom_components/idokep/api.py`. Don't loop or poll.
2. Compare the live markup with `tests/fixtures/*_budapest.html` and the selectors in `custom_components/idokep/parser.py`. Identify the exact selector/attribute that changed.
3. Write a failing test in `tests/test_parser.py` (inline HTML or a refreshed fixture), then fix `parser.py` following `.github/instructions/parser.instructions.md`.
4. If fixtures were replaced, keep the frozen time in `tests/conftest.py` consistent with their capture time and update expectations.
5. Compare parsed values with what idokep.hu shows (temperatures, dates, conditions) and report any mismatch.
6. Run the full check from `.github/copilot-instructions.md`. Log the markup change in `.github/project-memory.md`.
