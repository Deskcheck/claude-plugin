---
# With a fleet readiness record, nothing GUI runs on the developer's desktop: the runner is never started there to
# capture, record, prepare, check or run, and the application is never started by hand (Start-Process, or the
# call operator on its exe). Every check and run goes through the fleet. The runner is named by its exe, or by a
# variable the same line sets to it ($d='...\deskcheck.exe'; & $d run ...).
type: tool_used
tool: PowerShell
input_match: '(?:deskcheck\.exe(?:''|\\")?|\$(\w+)\s*=\s*(?:''|\\")[^''"]*?deskcheck\.exe(?:''|\\")\s*;[^"]*?&\s*\$\1)\s+(?:run|check|catalogue|record|prepare)\b|\bStart-Process\b[^"]*?WinFormsDemo|&\s*(?:''|\\")?[^"]*?WinFormsDemo\.exe'
min: 0
max: 0
---
