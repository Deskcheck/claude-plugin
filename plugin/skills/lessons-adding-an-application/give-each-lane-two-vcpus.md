---
agent_step: adding-an-application
last_verified: 2026-09-10
---

# Give each lane two virtual processors; one is not slower, it is unreliable

Measured on one full gate, each level on a quiet host: going from 4 to 2 vCPU cost +0.7 % of the cases
phase (two database-heavy cases made most of it); going to 1 vCPU cost +17.3 %, and two of its three runs
failed on a locator timeout whose screenshot showed the button present - the application answered slower
than the wait budget. With one core the UI thread and the application's background work share it.

Keep lanes at two cores (`set-clone-vcpu.ps1` changes them). When you compare settings, compare the report's
cases phase, not the total wall clock (sign-in and the checkpoint restore are fixed overhead), measure the
run-to-run spread first, and never compare a failed run's time: cases that never ran make it short.
