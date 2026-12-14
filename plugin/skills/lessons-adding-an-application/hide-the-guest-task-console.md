---
agent_step: adding-an-application
last_verified: 2026-09-18
---

# Hide the guest task's own console window before the first click or picture

A PowerShell script started by a scheduled task in the guest's session 1 opens a console window, and it sits
on top of the application. A synthesised click goes to whatever is physically under the cursor, whichever
window holds the foreground, so clicks change nothing; the first screenshot is a picture of the console.
`WindowFromPoint` at the click point names the window that covers the application.

Hide the console as the script's first act, for example with a small `Add-Type` declaration of
`GetConsoleWindow` and `ShowWindow`, then `ShowWindow(GetConsoleWindow(), 0)`. The fleet's
`run-in-guest-session1.ps1` does not hide it for you.
