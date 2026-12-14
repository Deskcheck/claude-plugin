---
agent_step: before-a-run
last_verified: 2026-09-26
---

# The fleet needs Hyper-V Administrators in the token, not an elevated shell

Driving lane VMs needs the user to be in the local `Hyper-V Administrators` group, and the group counts
only in a token created after it was added: one sign-out and sign-in, then a restart of Claude Code, whose
process (and every shell it starts) still carries the old token. Until then Hyper-V calls fail with access
denied, however often the run is retried.

Elevation is not the fix and not needed: the fleet's lease mutex is a `Global\` mutex, and a basic-user
token creates and acquires one without `SeCreateGlobalPrivilege` (measured with
`runas /trustlevel:0x20000`). Check the group in the token the shell actually has:

```powershell
whoami /groups | Select-String 'Hyper-V Administrators'
```

No line: the membership is missing or not yet in this logon. Ask the test author to add it or to sign
out and in, and restart the session - do not elevate the run.
