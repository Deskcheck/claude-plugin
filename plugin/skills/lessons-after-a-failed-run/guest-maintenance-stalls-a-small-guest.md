---
agent_step: after-a-failed-run
last_verified: 2026-10-04
---

# An application that misses its start-up time-out late in a long run may be Windows maintenance

About 17 to 19 minutes after each restore, the guest's automatic maintenance (ngen, Defender scans,
compatibility telemetry, component cleanup, shadow copies) starved a 2-vCPU guest for 30 to 60 s, and an
application launched in that stretch missed its 30 s start-up time-out. It showed as a long-running
intermittent failure that moved between cases and suites. The first two minutes after any restore also
spike (the restore settling), so a launch there can miss too.

Fix: compare the failed step's time with the run's restore time before blaming the runner or the case.
A miss at about 17-19 minutes is maintenance; the cure is in the golden image, not the case: turn
maintenance off (`MaintenanceDisabled` = 1, the maintenance scheduled tasks disabled, Defender's scheduled
and catch-up scans off, the ngen queue drained), wait for the guest to go quiet, then re-take the lanes.
Measured after that: guest CPU 1-6% from minute 3 to 35, and the intermittent failure gone. That is a
golden-image change for the person; report the timing that points to it.
