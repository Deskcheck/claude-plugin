---
agent_step: windows-shell
last_verified: 2026-10-16
---

# Write scripts for Windows PowerShell 5.1, not PowerShell 7

Windows ships Windows PowerShell 5.1, and the agent's PowerShell tool, scheduled tasks and many CI runners use
it. It has no `&&` or `||` pipeline chains, no ternary `?:`, no `??` and no `?.`: each is a parse error that
stops the whole script before its first line runs.

Fix: chain with `A; if ($?) { B }`, and write `if`/`else` and explicit `$null -eq` checks. Test a script with
`powershell.exe`, not `pwsh`.
