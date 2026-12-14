---
agent_step: adding-an-application
last_verified: 2026-09-02
---

# `Stop-VM` is refused while a limited account is signed in to the guest

A graceful `Stop-VM` asks the guest's signed-in session to shut down. On a lane that session is the console
account, a standard user, which on Windows Server lacks the right: the call fails with 0x80070005 (access
denied).

When a checkpoint restore comes next, `Stop-VM -TurnOff` is right: the restore throws the guest's state away
anyway. When the next start is a cold boot, shut down from inside the guest as an administrator
(`Stop-Computer -Force` over PowerShell Direct): repeated hard turn-offs count as bad shutdowns, and Windows
then stops on its recovery screen and waits there.
