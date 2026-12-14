---
agent_step: windows-shell
last_verified: 2026-10-13
---

# Read the branch's pipeline after each push, once it has finished

In a long run of pushes, a red job went unnoticed for three days and about 40 pushes; later, a pipeline read
while it was still running was taken as a result, and five more pushes went out on red. The failing test
passed locally because it ran a script whose default path used a drive letter the CI runner did not have.

Fix: read each push's pipeline once it has finished (at the latest before the next push); a red job is a
finding for the current task. Tests that run scripts with machine-path defaults pass temporary paths
instead.
