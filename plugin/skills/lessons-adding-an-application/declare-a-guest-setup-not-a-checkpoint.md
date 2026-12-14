---
agent_step: adding-an-application
last_verified: 2026-11-11
---

# Declare machine state as a guest setup script, not a checkpoint of your own

An application that needs machine state the golden image does not hold - a local database server with its data,
a firewall rule, an address pinned to a stub server - tempts you to prepare one lane by hand and take a checkpoint
of your own on it. A consuming project did that (2026-11-05): its runs could go to that one lane only, every
fixture change meant taking the checkpoint again by hand, and the checks it needed on a second lane waited.

Declare the state instead: `[fleet] guest_setup = "gui-tests/fleet/guest-setup.ps1"` in `deskcheck.toml` (a
`.ps1` inside a tree the fleet pushes). Every restored run runs it in the guest as the guest administrator after
the push and before the verb, with `-GuestRoot` and `-PayloadDir`; large binaries it installs (an installer, a
server archive) stay out of the repository and go in `[fleet] guest_setup_payload` of the project-root
`deskcheck.local.toml` (the machine-wide one refuses it: it would reach every project with a guest setup).
A failure or the timeout (`guest_setup_timeout_s`, 600 s unless set) refuses the run with 71 and the log's tail,
so a broken setup never reads as a failed case. Every lane then serves the project from `golden-idle`, and the
run's provenance names the script's hash. Make the script safe to run on every restored guest: it starts from
the checkpoint each time. It runs with no input (`-NonInteractive`, stdin empty), so a `Read-Host` or a
confirmation errors at once: set `$ErrorActionPreference = 'Stop'` so that error fails the step instead of
running on.

It runs as the guest administrator in session 0 (PowerShell Direct), not as the `guest_user` the verb runs as at
the console: HKCU keys, user DSNs and CurrentUser certificates it writes land in the wrong profile, so write
machine-wide state (HKLM, system DSNs, LocalMachine certificates). A process it starts may die when the session
ends: make long-lived state (a stub server) a service or a scheduled task. A reboot ends the run without a result
(70), and an installer's 3010 ("reboot required") is a nonzero exit that refuses the run (71) - map it to 0 in
the script when the reboot is not needed. The SQL Server repair runs before the setup, so the engine, its service
and the login must be in the golden image; the setup adds the data.
