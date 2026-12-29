---
name: lessons-before-a-run
description: Use before a run - before every Deskcheck fleet line that runs, checks or captures (also when the gate or new-test-case skill is about to start one), and before any GUI run on a desktop. Traps that cost runs: host memory and disk, one fleet run at a time, leases, which build and runner the lane will run, the worktree, time-outs, and where GUI work may run at all.
---

# Lessons: before a run

What Deskcheck's maintainers learned the hard way about the moment before a run: each lesson is one rule,
why it matters and what to do. Open the lesson files that match the run you are about to start before its
first fleet line: a line here is only the lesson's summary, and its file holds what to do.

- [Check the host's free memory and disk](check-host-memory-and-disk.md) - `-Health` reads neither, and a
  short host turns a passing suite into timing failures.
- [One fleet run at a time per session](one-fleet-run-at-a-time.md) - a second launch from your session can
  turn the first run's lane off.
- [Never delete a lease file](never-delete-a-lease.md) - the fleet reclaims a stale lease itself; a live
  one is a run in flight.
- [Touch a lane VM only through the fleet entry](drive-a-lane-only-through-the-fleet.md) - work in a lane
  without the fleet's lease is restored away under you.
- [Never pipe a fleet run into `Select-Object -First`](never-pipe-a-fleet-run-into-select-object.md) - the
  filter ends the run mid-way.
- [Size `-TimeoutMinutes` to the whole run](size-the-timeout-to-the-run.md) - a time-out ends the run with
  no result; the evidence keeps the verdicts so far and says where it hung.
- [Pause Windows Update before a long run](pause-host-updates-before-a-long-run.md) - a planned host restart
  ends every lane without a trace in the run.
- [Hyper-V Administrators, not elevation](hyper-v-administrators-not-elevation.md) - the group counts only in
  a new logon, and the lease mutex needs no elevation.
- [Start from the worktree that changed](run-from-the-worktree-that-changed.md) - from another folder the
  fleet tests another tree and reports it green.
- [Check which build the lane will run](check-which-build-the-lane-will-run.md) - compare the exe's SHA-256
  with the provenance header, since a clean `git status` proves nothing.
- [Rebuild the runner in Release](rebuild-the-runner-in-release.md) - the lane runs the last Release build,
  and a Debug build changes nothing there.
- [Check the adapter is compiled in](check-the-adapter-is-compiled-in.md) - an exe built without the
  adapter's define fails like a product defect; scan it as UTF-16.
- [Read the fixture and catalogue headers first](read-fixture-and-catalogue-headers-first.md) - they hold
  what earlier sessions already paid lanes to learn.
- [A database overwritten by hand needs
  `deskcheck db adopt`](a-database-overwritten-by-hand-needs-db-adopt.md) - without the runner's marker the
  restore is refused; the developer claims it, never the agent.
- [Know the expected case count](know-the-expected-case-count.md) - derive it from the enrolment, since a
  partial gate can still print a pass.
- [Send every GUI action to the fleet](gui-work-goes-to-the-fleet.md) - dumps, demos and one-off launches
  too, without asking; the desktop only when asked.
- [A desktop run measures the desktop as well as the application](a-desktop-run-measures-the-desktop.md) -
  its verdict counts as much as a lane's, and the same case can pass in the lane and fail there.
- [Unlock the desktop before a desktop run](unlock-the-desktop-before-a-desktop-run.md) - on a locked
  desktop screenshots show the wallpaper and UIA sees almost nothing.
- [Watch a lane in a basic session, and only watch](watch-a-lane-in-a-basic-session.md) - vmconnect with
  `-PassThru`, close it by its Id; input and the pointer reach the guest; the window shows a boot first.
- [No GUI tests on a service CI runner](no-gui-tests-on-a-service-ci-runner.md) - session 0 swallows input
  and has no keyboard layouts.
- [Disconnect, never sign out, a runner's session](disconnect-never-sign-out-a-runner-session.md) - a
  sign-out, or a disconnected-session time limit, kills an interactive runner mid-job.
