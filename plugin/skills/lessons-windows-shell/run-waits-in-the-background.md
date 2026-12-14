---
agent_step: windows-shell
last_verified: 2026-10-07
---

# Run wait and polling loops in the background, not as a foreground sleep

A foreground `until ...; do sleep ...; done` blocks the session for as long as it waits: in 30 days, 1,727
foreground polling calls blocked sessions for 57.5 hours.

Fix: before a wait loop, ask "do I have other work?". If yes, start the wait in the background (the
tool's background mode or a monitor) and go on; keep foreground waits under about a minute, and give
every wait a deadline.
