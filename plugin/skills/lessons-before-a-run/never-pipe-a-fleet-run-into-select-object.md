---
agent_step: before-a-run
last_verified: 2026-10-15
---

# Never pipe a fleet run into `Select-Object -First`

`Select-Object -First <n>` stops the pipeline as soon as it has its n lines, and that stops the command
upstream of it: the fleet entry is ended mid-run, with no verdict, while its lane is still up. The next
launcher then finds the lease's holder gone and recovers the lane (`holder gone, recovering`). A line
meant only to shorten the output has killed the run.

Run the fleet entry on its own line and read its output whole, or let it write to a file and read the
lines you need from the file afterwards:

```powershell
deskcheck-fleet -Arguments 'run suite <name>'
```

The same goes for any filter that stops early (`Select-String -List`, `| head` in Git Bash): never put
one after a running fleet command.
