---
agent_step: windows-shell
last_verified: 2026-10-04
---

# When every agent session slows down, check the kernel paged pool first

When every session got slow and hooks timed out, the hooks were not at fault: a driver leaked handles on each
process start, the paged pool reached 17.6 GB after ten days, and every process start took 2 to 9 seconds.
Process churn fed the leak: hooks, and a status line run with `npx -y` every few seconds.

Fix: read `(Get-Counter '\Memory\Pool Paged Bytes').CounterSamples.CookedValue` and the processes with the
highest handle counts (`Get-Process | Sort-Object HandleCount -Descending | Select-Object -First 5`) before
you blame hooks. Reboot, remove the leaking driver, and install status-line tools locally instead of running
them with `npx -y`.
