---
agent_step: after-a-failed-run
last_verified: 2026-09-06
---

# A Shutdown Event Tracker in the failure picture means the lane's golden image was sealed with it

A checkpoint restore plus `Start-VM` looks like an unclean power cycle to the guest, so Windows Server may
show its Shutdown Event Tracker ("Why did the computer shut down unexpectedly?", a `#32770` dialog of
`shutdown.exe`) on the desktop, where it takes the foreground. The first click or key of the case then goes
to the tracker, and the failure reads as a missed control or a window that is not in the foreground.

The fleet guards against it three ways: `prepare-gui-guest.ps1` turns the tracker off by policy
(`ShutdownReasonOn` = 0), `take-golden-idle.ps1` refuses to seal a checkpoint with it open, and each run
ends any `shutdown` process before the runner starts. So when the picture shows it, the lane was prepared or
re-sealed by hand around those scripts.

Fix: do not change the case. Report the lane and the picture; the remedy is to set the policy in the guest
and re-take that lane's checkpoint with the fleet's script - a change to the lane, the person's to make.
