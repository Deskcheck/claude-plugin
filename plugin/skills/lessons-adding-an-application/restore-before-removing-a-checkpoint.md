---
agent_step: adding-an-application
last_verified: 2026-09-10
---

# Restore `golden-idle` before you remove it, or the next checkpoint captures a dirty guest

Deleting a Hyper-V checkpoint merges the current differencing disk into its parent: it keeps the state the VM
is in now and throws the checkpoint's away. Removing `golden-idle` straight after a run bakes that run's
leftovers (the pushed build, the application's settings, a changed database) into the disk, and the
checkpoint you take next carries them into every future run on that lane. Nothing reports it.

Restore `golden-idle` first, turn the VM off, then remove the checkpoint and wait until `(Get-VM).Status` no
longer says it is merging. If a lane does end up dirty, the golden image is read-only: delete the clone and
create it again with `clone-gui-vm.ps1`. A clone made by hand gets no project step
(`gui-tests/fleet/new-lanes.ps1`, a seed refresh, for one): run `/deskcheck:lanes` again, or the Write command
its step 6 gives, before the lane's first run.
