---
agent_step: windows-shell
last_verified: 2026-09-19
---

# A byte-order mark on a file that should have none is the mark of a PowerShell round-trip

Many compilers read a UTF-8 file with or without a BOM, so a stray BOM is harmless in itself. But when a
project's convention says "no BOM" for a file type (C# sources, data files), a BOM that appears is the
fingerprint of a `Get-Content`/`Set-Content` or `Out-File` round-trip, and such round-trips have corrupted
file content before. Treat it as a canary: look at the rest of the file's diff.

Write such files with the Edit or Write tool, or from Python in binary mode; never round-trip them through
PowerShell's text cmdlets. Before you "fix" a BOM, check the committed state (`git diff` on line 1): on a
branch where the BOM is already committed, the Edit tool keeps it and it is not new. Does the file start with
a UTF-8 BOM?

<!-- check: git-bash; yes: "\ufeffa\n"; no: "a\n" -->
```bash
[ "$(head -c 3 <file> | od -An -tx1 | tr -d ' \n')" = efbbbf ] && echo yes || echo no
```

<!-- check: powershell; yes: "\ufeffa\n"; no: "a\n" -->
```powershell
$b = [IO.File]::ReadAllBytes(<file>); if ($b.Length -ge 3 -and $b[0] -eq 0xEF -and $b[1] -eq 0xBB -and $b[2] -eq 0xBF) { 'yes' } else { 'no' }
```
