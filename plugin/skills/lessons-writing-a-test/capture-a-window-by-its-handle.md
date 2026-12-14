---
agent_step: writing-a-test
last_verified: 2026-09-27
---

# Capture a window by its handle: windows of the same size stack

Two forms of one application can both be 1280x800 at (0,0), so a screen capture of "the main form" shows
whichever is on top. `CopyFromScreen` copies pixels, not a window; the picture then shows the wrong form and
the conclusion drawn from it is wrong.

Fix: capture by handle (`PrintWindow`), and print the top-level window list (class, rectangle, visible,
process id) beside every picture. If you must use `CopyFromScreen`, raise the target first and assert that
`GetForegroundWindow()` is it.
