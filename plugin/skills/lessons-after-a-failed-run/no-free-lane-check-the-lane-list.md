---
agent_step: after-a-failed-run
last_verified: 2026-09-20
---

# A "no free VM" refusal may be a short lane list, not a full fleet

A run refused for want of a lane (`no free VM in the fleet (<lanes>) - ...`, exit 71) looks the same
whether every lane is busy or the run only knows some of the machines. Measured: runs were refused twice
while another session held every lane on the list, with two more clones of the same fleet powered off and
idle - the list the launcher used was out of date, and the clones were nearly rebuilt as "missing".

Fix: compare the lanes the refusal names with `Get-VM` on the host before you call the fleet full. The
lanes come from `-Fleet`, or from `vm_prefix` and `vms_in_group` in the `[fleet]` block of
`deskcheck.local.toml`; the run's first line says which (`fleet settings: built-in defaults ...` means one
default lane). A machine on the host that is not on the list is a configuration question for the person,
not a lane to take with `-Vm` behind the project's back.
