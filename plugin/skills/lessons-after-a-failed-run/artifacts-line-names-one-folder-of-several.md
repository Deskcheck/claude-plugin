---
agent_step: after-a-failed-run
last_verified: 2026-09-21
---

# The `Artifacts:` line names one run folder; the evidence can sit in several

Cases live with the feature that owns them, so one `run enrolled` brings evidence home into every feature
folder whose cases ran, each in a run folder of the same name. The `Artifacts: <n> file(s) -> <path>`
line counts all of them but names only the first. Measured: the named folder held two files while nearly
all of the announced count sat under another feature's folder of the same run id, and the run was read as
truncated though nothing was lost.

Fix: before you call a fetch empty or a run cut short, look for the run folder's name under every feature's
artifacts folder and count the case folders there. Every case folder carries the whole suite's
`report.txt` and `junit.xml`, so any one of them gives the suite's result.
