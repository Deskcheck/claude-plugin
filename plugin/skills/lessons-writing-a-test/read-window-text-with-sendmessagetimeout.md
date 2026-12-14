---
agent_step: writing-a-test
last_verified: 2026-09-06
---

# Read another process's window text with `SendMessageTimeout`, never `SendMessage`

`SendMessage(WM_GETTEXT)` waits for the target's thread. While that thread is busy the call hangs, and
nothing reports it: one probe stalled 11 minutes on the first control it read.

Fix: `SendMessageTimeoutW` with `SMTO_ABORTIFHUNG` and about 3 s, and treat a time-out as "busy", not as
"empty". `PrintWindow` is synchronous too: check `IsHungAppWindow` before you call it.
