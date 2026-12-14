---
agent_step: before-a-run
last_verified: 2026-09-09
---

# Touch a lane VM only through the fleet entry, which holds its lease

The lease is the only thing that makes a lane yours, and it is held by a process identity, not by a
session. Work done on a lane VM outside the fleet entry - hand-driving the guest over PowerShell Direct,
copying files in with `Copy-VMFile`, or changing its checkpoint - takes no lease, so the lane looks free:
another session's run restores the checkpoint underneath you and pushes its own tree. Measured: a capture
destroyed four minutes in; a checkpoint retake left a lane with no checkpoint at all, out of service for
everyone. It shows only as a run or a poll that silently died.

A lease taken by hand from one shell call is worse than none: the call's process exits, the lease goes
stale over a running VM, and the fleet will not reclaim that state - the lane is blocked until a person
clears it. And a lease taken before a statement that throws leaks the same way.

So run every GUI action in a lane through `deskcheck-fleet`. A script that must work on a lane through the
fleet module claims, renews and releases its lease inside one long-lived process, with the claim inside
the `try` whose `finally` releases it. Checkpoint surgery belongs on a lane no other session is using.
