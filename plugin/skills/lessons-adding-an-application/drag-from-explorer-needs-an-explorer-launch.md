---
agent_step: adding-an-application
last_verified: 2026-09-15
---

# An application started from the agent's shell cannot take a file dragged from Explorer

The agent's shell gives a process it starts the shell's own token, which can run at a higher integrity level
than `explorer.exe`. UIPI forbids a lower-integrity process to post window messages to a higher one, so a
file dragged from Explorer shows the no-drop cursor, nothing reaches the application, and no error is raised
anywhere: it reads like a broken drop handler or a wrong coordinate.

Before theorising, compare the two integrity levels (`GetTokenInformation(..., TokenIntegrityLevel)` of the
application and of `explorer`). For a hand check of a real drag, start the application through Explorer, for
example `Start-Process explorer.exe -ArgumentList '<launcher>.cmd'`, and verify the process afterwards: that
launch is fire-and-forget and silently did nothing about one time in three. The runner's `drop` verb is not
affected: it does not perform the gesture.
