---
agent_step: windows-shell
last_verified: 2026-10-20
---

# A PowerShell function returns every bare value it emits, not only its return

Inside a function, a bare string or any uncaptured value goes into the output, so `function F { 'chatter';
return 42 }` returns an array of two (measured 2026-10-20). Diagnostic messages then vanish into the caller's
variable, and a caller that expected a number fails with an error such as "cannot convert Object[] to
UInt32".

Fix: write diagnostics with `Write-Host` (or `Write-Verbose`), and send values you do not want to `$null`
(`$null = $list.Add($x)`).
