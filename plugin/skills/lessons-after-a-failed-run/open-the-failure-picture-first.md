---
agent_step: after-a-failed-run
last_verified: 2026-09-22
---

# Open the failure picture before you read any code

A failure message names the failed action and what the runner found there, and it reads like a fault in
whatever the branch just changed: a locator, a catalogue entry, a wait. The screenshot taken at the failed
step (the `FAIL-<case>-...png` that `report.txt` names under `Failures:`) often settles in one look what an
hour of reading would not: another window in front of the application, a dialog nobody expected, a
half-painted form, the wrong row. Measured: a click failed right after a locator rewrite had landed, the
rewrite was the obvious suspect, and it was wrong - the picture showed a console window over the control.

Fix: open the picture first and say what it shows; only then form a theory about the cause. Drop a theory
the picture contradicts, however well the code seems to support it.
