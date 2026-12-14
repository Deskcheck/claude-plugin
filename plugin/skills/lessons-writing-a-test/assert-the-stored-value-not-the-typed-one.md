---
agent_step: writing-a-test
last_verified: 2026-07-20
---

# Assert what the application stored, not what the case typed, where it transforms input

An application may reformat, cut or normalise what is typed: a number typed as `045` was stored as `04`. An
assertion that expects the typed text then fails on a correct application, and the failure reads as a
product defect.

Fix: before you write the expected value, find out what the application stores for that input. Assert the
stored value with `assert sql`, or assert on a field the application keeps exactly as typed (a name rather
than a reformatted number).
