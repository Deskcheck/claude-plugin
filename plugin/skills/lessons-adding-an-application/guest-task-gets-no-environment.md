---
agent_step: adding-an-application
last_verified: 2026-09-18
---

# A guest scheduled task does not inherit your environment: pass its input in a file

A task started by the Task Scheduler gets its own environment, not the one of the session that registered
it. An action list or a setting handed over in an environment variable arrives empty, and the script then
does nothing, or its defaults, without an error.

Write the input to a file in the guest and read it there. With the fleet's `run-in-guest-session1.ps1`, pass
an action list as `-ActionFile` and named values as `-ScriptArguments @{ Key = 'value' }` (each becomes
`-Key 'value'` on the task's command line).
