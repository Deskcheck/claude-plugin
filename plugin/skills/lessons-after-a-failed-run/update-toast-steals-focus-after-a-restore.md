---
agent_step: after-a-failed-run
last_verified: 2026-10-18
---

# "Not in the foreground" early in a run can be a Windows Update toast, not the application

About 39 s after a restore from the golden checkpoint, a "Windows Update - Updates are available" toast
can show for under 10 s and take the focus. A case acting in that window fails with its form shown but
"not in the foreground", and its picture may show the application's window with its taskbar button
flashing. Measured: it failed an authoring run, and once a freshly relaunched start window was shown but
not in the foreground; neither reproduced on re-runs (three of three, twice, on another lane).

Fix: re-run before you suspect the case or the application. If it repeats on one lane, read the time of
the failed step against the restore time. The cure belongs in the golden image (update the guest's
Windows, or quiet its notifications, then re-take the lanes from it), not in a single lane and not in a
wait added to the case. To see it, boot the lane from its golden checkpoint while its lease is free and
grab Hyper-V console thumbnails over the first minute.
