---
agent_step: before-a-run
last_verified: 2026-09-14
---

# A desktop run measures the desktop as well as the application

A lane is a clean machine of a known shape. A run on the developer's own desktop measures their resolution,
DPI, locale and file-picker state as well as the application. Measured: a case that passed every time in the
lane failed on its first step on the desktop with `unexpected window '<form>' is not on the interruption
allow-list`, most likely from geometry, since catalogues are captured at the lane's resolution and clicks are
form-relative. Neither result was wrong; they answered different questions.

A desktop run and a lane run are equal: each gives a verdict. When a run goes to the desktop (no fleet
readiness record, or the test author asked for it), report its verdict and that it ran on the desktop.
When the same case passes in one place and fails in the other, compare the two before naming a cause: a
desktop failure where the lane passed points first at the desktop's own state (resolution, scaling, a
window of its own), and a desktop pass does not clear a lane failure.
