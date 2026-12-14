---
agent_step: writing-a-test
last_verified: 2026-09-28
---

# Pin a view that shows today's date before you approve its `look` baseline

A view that opens on today - a scheduler, a calendar, a "this week" list - draws something different every
day. One scheduler opened on today and shaded the working hours, so its `look` failed on a run that crossed
midnight. A mask only hides the part that moves; it cannot hide a whole grid that shifts.

Fix: before the `look`, drive the view to a fixed date (navigate to one fixed day in the case, or stage it
in the fixture), then approve the baseline. Read the approved picture for anything else tied to the clock.
