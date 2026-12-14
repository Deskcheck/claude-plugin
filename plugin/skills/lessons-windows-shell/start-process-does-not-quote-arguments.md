---
agent_step: windows-shell
last_verified: 2026-10-20
---

# Start-Process -ArgumentList does not quote an element that contains spaces

`Start-Process powershell -ArgumentList '-File', $script, 'run suite one'` delivers `run`, `suite` and `one`
as three arguments (measured 2026-10-20). Once, the third word landed on another parameter and the call
failed 30 seconds later with a type-conversion error that looked nothing like a quoting bug.

Fix: quote such an element yourself: `'-Arguments', ('"' + $value + '"')`, or pass a single argument string
you built and quoted.
