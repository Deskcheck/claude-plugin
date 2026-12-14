---
agent_step: after-a-failed-run
last_verified: 2026-10-30
---

# Most Hyper-V errors in the host's event logs are routine noise, not the cause of a failed run

Two kinds of error fill the logs on a healthy fleet host and look like the culprit:

- WMI-Activity `0x80041032` / `0x800706BE` on an `ExecNotificationQuery` over `Msvm_CopyFileToGuestJob` or
  `Msvm_ConcreteJob`: every `Copy-VMFile` cancels its own completion subscription, so a run that pushes a
  tree leaves hundreds of them. They measure load, not failure, but heavy load is a lead: count them per
  `ClientProcessID` first. A process with about 50 or more is pushing file by file, and on one measured fleet
  every Hyper-V fault came after such a burst (hundreds in the 15 minutes before).
- VMMS event 20790 "Failed to set security info ... Access is denied" on the golden and lane base disks,
  on every power-off and restore.

The real signal is anything else from the virtualization provider: a cancelled query (not a notification
subscription) or a `0x80041013` provider-load failure. Measured: such errors appeared at a few per hour
about twelve hours before a "Call cancelled" broke a run. The WMI-Activity log is circular, and on a host
with Delivery Optimization most of a 20 MB log was its adapter polls, so it held less than two days.

Fix: count the copy subscriptions per client process, then filter out the notification queries and 20790
before you name a cause; read the evidence file the
fleet saved under `%ProgramData%\Deskcheck\hyperv-faults` (the hourly probe's: `%ProgramFiles%\Deskcheck\hyperv-probe-log`)
rather than the live log. Enlarging the log
(`wevtutil sl Microsoft-Windows-WMI-Activity/Operational /ms:<bytes>`) needs an elevated shell: the person's.
