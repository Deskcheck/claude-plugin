---
agent_step: windows-shell
last_verified: 2026-10-19
---

# Diagnose PATH from the registry, never from a long-lived shell

A running shell keeps the PATH it inherited when it started. A session shell listed 3,547 characters
including two uninstalled compiler versions while the machine PATH in the registry had 1,996 and none of
them; a cleanup prepared from the shell's view would have re-added 12 stale folders. A bare tool name on PATH
may also be another version than the one you mean: a bare `dcc32` was the newer compiler even after the older
version's environment script had run.

Fix: read the user and machine `Path` values from the registry, unexpanded:
`(Get-Item 'HKCU:\Environment').GetValue('Path', '', 'DoNotExpandEnvironmentNames')`, and the machine key
`HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment`. Verify in a new terminal, and call a
tool whose version matters by its full path.
