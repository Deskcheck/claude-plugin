---
agent_step: adding-an-application
last_verified: 2026-09-10
---

# Restoring a running-state checkpoint leaves the VM Saved: poll it to Off before changing it

`golden-idle` holds memory, so `Restore-VMSnapshot` leaves the VM `Saved`, not `Off`, and the state is not
settled the instant the cmdlet returns: one reading right after it said `Off` and the VM was `Saved` a moment
later. `Set-VM` then refuses ("Cannot change the processor settings of virtual machine ... while it is in a
saved state"), and `Stop-VM -TurnOff` does not clear a saved state.

Poll until the VM is `Off`: `Saved` -> `Remove-VMSavedState`, `Running` or `Paused` -> `Stop-VM -TurnOff`,
anything else -> wait and read again. Never branch once on a single reading. In a script that changes a lane,
keep the turn-off in its own `try`, so a throw there does not skip releasing the lane.
