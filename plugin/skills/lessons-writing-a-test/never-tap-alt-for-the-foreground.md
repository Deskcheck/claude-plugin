---
agent_step: writing-a-test
last_verified: 2026-09-04
---

# Never tap Alt to win the foreground

The widely repeated trick "press Alt, then call `SetForegroundWindow`" puts the window into menu mode, and
the menu swallows the very next keystroke. It shows as an intermittently broken shortcut: `Ctrl+Z` ignored
now and then, while a chord that presses Alt again (`Ctrl+Alt+U`) always works.

Fix: `SystemParametersInfo(SPI_SETFOREGROUNDLOCKTIMEOUT, 0)` plus `AttachThreadInput`: attach your thread
to the current foreground thread and to the target's, call `BringWindowToTop` and `SetForegroundWindow`,
then detach. Then check that it worked (the lesson on checking the foreground). In a case, `key <Form> Alt`
is a keystroke the test means, never a way to gain the foreground.
