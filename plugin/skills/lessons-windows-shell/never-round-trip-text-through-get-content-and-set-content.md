---
agent_step: windows-shell
last_verified: 2026-10-16
---

# Never round-trip a file through Get-Content and Set-Content in Windows PowerShell

Windows PowerShell 5.1 `Get-Content` reads a BOM-less UTF-8 file as the ANSI code page (cp1252 on a
Western machine), and `Set-Content` and `Add-Content` write ANSI by default, so a round-trip double-encodes
every non-ASCII character. `Out-File` and `>` write UTF-16 or UTF-8 with a BOM depending on the host.

Fix: edit files with the Edit tool or Python. When a script must write text, say the encoding every time
(`-Encoding utf8`, which in 5.1 adds a BOM), or use `[IO.File]::WriteAllText($path, $text, (New-Object
Text.UTF8Encoding $false))` for UTF-8 without one.
