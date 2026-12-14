---
agent_step: after-a-failed-run
last_verified: 2026-10-18
---

# A Hyper-V "Call cancelled" is a host fault, not a missing lane - never rebuild the VM

The host's Hyper-V WMI provider sometimes stops answering: `Get-VM` fails with `Call cancelled`
(0x80041032) or `Provider load failure` while the `vmms` service still reads Running. Lanes then look
missing, and a run is refused (71) or `-Health` names lanes it cannot see. Measured: a lane "vanished" and
looked rebuilt by someone else; its VM id and checkpoints were unchanged, and the WMI-Activity log held
the cancelled query on that VM at that second. Older fleet code read any `Get-VM` error as "does not exist
on this host"; the fleet now asks three times and says `Hyper-V did not answer, even when asked again
(...). This is a host fault, not a missing VM or checkpoint - do not rebuild it`, and saves the host's events under
`%ProgramData%\Deskcheck\hyperv-faults`.

Fix: never remove, re-clone or touch the lane. Most faults clear within seconds to a couple of minutes:
run `deskcheck-fleet -Health` again. One that stays clears with `Restart-Service vmms` (running VMs keep
running); that is a host change, so ask the person first. Measured: it worked from a non-elevated shell
for an account with rights on the service, though the fleet's message says admin. Keep the saved evidence
file for the report: the log that shows the cause is circular and soon overwritten.
