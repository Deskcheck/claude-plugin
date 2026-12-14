---
agent_step: windows-shell
last_verified: 2026-11-30
---

# Invoke-Pester overwrites the caller's $p and $d

Pester 6.1.0 sets `$p` and `$d` in the scope that calls `Invoke-Pester`, also from a script started with
`-File`: after the call, `$p` holds the path of the module's own `Pester.ScriptScope.ps1` and `$d` a hashtable
(measured 2026-11-30; other names such as `$f`, `$path` and `$file` kept their values). An ad-hoc command
saved a file's text, set `$p` to its path, ran the tests and put the text back with `Set-Content $p` in a
`finally`. The write went into `Pester\6.1.0\Pester.ScriptScope.ps1`, and every Pester run on the machine,
every gate included, failed with "parameter name 'ScriptBlock'" until the file was restored.

Fix: hold nothing you write back in a variable set before `Invoke-Pester`. Put a file back with git
(`git restore <file>`) only when it had no uncommitted edits before the change (`git diff --quiet -- <file>`),
or after a WIP commit: git brings back the committed copy, so uncommitted work in the file is lost.
Otherwise copy the file to a temp path before the change and copy it back after, with that path in a long
name, or run the tests in a child (`powershell -NoProfile -File ...`), whose variables cannot reach yours.
A Pester install that now fails every file is repaired, while no gate runs (a running one holds its files),
by reinstalling that version into the scope that holds the broken copy (`Install-Module Pester
-RequiredVersion 6.1.0 -Force -SkipPublisherCheck -Scope CurrentUser` for one under Documents; Windows
PowerShell 5.1 installs for all users by default, and that copy loads after the broken one), or by copying
the file from `Save-Module Pester -RequiredVersion 6.1.0 -Path <temp>` and comparing the two `Get-FileHash`.
