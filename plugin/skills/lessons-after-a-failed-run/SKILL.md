---
name: lessons-after-a-failed-run
description: Use after a failed run - a fleet or GUI run came back failed, with exit 70 or 71, or with no result - before you name a cause. Traps that make the environment look like the code - occlusion, focus thieves, a busy UI thread, lease collisions, Hyper-V faults that look like missing lanes, host memory and disk - and output that hides or misreports a result.
---

# Lessons: after a failed run

What maintainers learned the hard way while working out why a run failed or brought back no result. Read the
ones that match what the run printed or what its failure picture shows.

- [Open the failure picture before you read any code](open-the-failure-picture-first.md) - the screenshot at
  the failed step often settles in one look what an hour of reading would not.
- The application's own log files (an exception log, a stack trace) come home only when `[fleet] crash_logs`
  names them - in `deskcheck.toml`, in the project-root `deskcheck.local.toml`, or the gate's
  `-CrashLogs`; each run brings the ones it wrote into `<run folder>\crash-logs\`.
- [`found NoControlThere` after many steady asks means something covers the
  application](no-control-there-after-steady-asks-is-occlusion.md) - another window owns the point; the
  locator is right.
- [The guard found the target's parent: ask `locate` before you argue from the
  source](found-the-parent-ask-locate.md) - a sweep of the application's own answers shows where they change.
- [Re-run a lone red, alone, before you investigate it](rerun-a-lone-red-alone.md) - one suite on the same
  build tells a flake from a deterministic failure.
- [One red at the head of a shared-state chain is one failure](one-red-at-the-head-of-a-chain.md) - the
  members not run are its consequence.
- [Silence from the in-app adapter means the UI thread is busy](adapter-silence-is-a-busy-ui-thread.md) - no
  answer is the application at work, not a missing control; the facts after it, at a case's start and in the
  middle of a case, say whether the machine was the cause.
- ["window '<Form>' did not appear": read whether the application was still
  answering](window-did-not-appear-read-the-liveness-clause.md) - a swallowed action and a hang need opposite
  fixes; also for "could not be found for sure", "did not appear as one window", "was on screen but did
  not hold still", "was not shown enabled" and a hung /locate with "more than one window of the form is on
  screen".
- [A Hyper-V "Call cancelled" is a host fault, not a missing
  lane](hyperv-call-cancelled-is-not-a-missing-machine.md) - never rebuild the VM; re-check, and ask before
  restarting `vmms`.
- [Most Hyper-V errors in the event logs are routine noise](hyperv-event-noise-is-not-the-fault.md) - filter
  copy notifications and event 20790 before you name a cause.
- [Exit 70 with no artifacts after the reset is a lease
  collision](exit-70-with-no-artifacts-is-a-lease-collision.md) - wait for the other session, never delete its
  lease, and ask after three attempts.
- [Exit 70 with "Could not find file ...lease" is a claim race](lease-file-not-found-is-a-race.md) - re-run on
  an idle lane, and read a lease's `ProcessId` as JSON.
- [A "no free VM" refusal may be a short lane list](no-free-lane-check-the-lane-list.md) - compare the lanes
  it names with `Get-VM`.
- [A restore that ran out of disk leaves the clone broken](disk-full-restore-breaks-the-clone.md) - event
  18440, then "to ''" on every later restore, and `-Health` still says OK.
- [`Start-VM` failing with 0x800705AA is the host's memory](start-vm-0x800705aa-is-host-memory.md) - read the
  free memory and the largest processes before blaming the fleet.
- [A guest Running at 0% CPU with no heartbeat is parked at a
  prompt](guest-at-zero-cpu-is-parked-at-a-prompt.md) - more time and more turn-offs make it worse.
- [Every case not run on a database error after a restore: the guest's SQL Server is a
  zombie](guest-sql-server-lies-after-a-restore.md) - the fleet repairs it only for a declared `[database]`.
- [A Shutdown Event Tracker in the failure picture](shutdown-event-tracker-in-the-picture.md) - the lane's
  golden image was sealed around the fleet's scripts.
- ["Not in the foreground" early in a run can be a Windows Update
  toast](update-toast-steals-focus-after-a-restore.md) - re-run, and fix it in the golden image.
- [A start-up time-out late in a long run may be Windows
  maintenance](guest-maintenance-stalls-a-small-guest.md) - compare the failure time with the restore time.
- [A known flake seen again is one more sighting](a-known-flake-seen-again-is-a-sighting.md) - raise the
  existing item's count instead of opening a new one.
- [The `Artifacts:` line names one run folder of several](artifacts-line-names-one-folder-of-several.md) -
  look under every feature's artifacts before calling a fetch empty.
- [Count a run's cases by summing every suite line](sum-every-suite-line.md) - from a report written after
  you started the run.
- [A run that "never finishes" may have finished](a-redirected-log-is-utf16.md) - a PowerShell `*>` log is
  UTF-16, so strip the NULs before you search it.
- [Never `tail -f` a log that `Add-Content` writes](never-tail-a-file-add-content-writes.md) - the lock kills
  the script you are watching.
- [A cause the recorded facts cannot justify is a
  question](a-cause-the-facts-cannot-justify-is-a-question.md) - tie every claim in the report to evidence,
  or say it is unknown.
