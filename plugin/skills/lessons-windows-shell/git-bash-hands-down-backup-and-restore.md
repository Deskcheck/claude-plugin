---
agent_step: windows-shell
last_verified: 2026-10-26
---

# An elevated Git Bash hands down backup and restore privileges; a Deny rule does not hold

An elevated Git Bash enables `SeBackupPrivilege` and `SeRestorePrivilege` in its token, and every process
it starts inherits them enabled: a `powershell` run from the Bash tool lists both as `Enabled` in
`whoami /priv`, while the PowerShell tool's own session, in the same elevated sign-in, lists them
`Disabled`. With them enabled a delete goes through whatever the file's ACL says. Measured 2026-10-26: a
file with a Deny Delete rule for the current user, in a folder that denies DeleteSubdirectoriesAndFiles,
was deleted by `[IO.File]::Delete` from the Bash tool and refused from the PowerShell tool. Two
`Switch-InnoAppFolders` tests that deny a delete failed every time in a gate run from Bash and passed from
PowerShell, which looked like a flaky test.

Fix: a test whose premise is "this process cannot delete or write that file" must make it so, not assume
it. `Disable-InnoTestDeleteBypass` in `build\tests\InnoSetup.TestSupport.ps1` turns the two privileges off
for the tests and `Restore-InnoTestDeleteBypass` turns them on again. When an access check behaves
differently in the two tools, compare `whoami /priv` in each before calling anything flaky.
