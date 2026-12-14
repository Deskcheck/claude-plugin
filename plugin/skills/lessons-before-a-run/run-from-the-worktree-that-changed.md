---
agent_step: before-a-run
last_verified: 2026-09-05
---

# Start the fleet from the worktree that changed, or it tests another branch green

The fleet entry and the tree under test are separate things. `-Worktree` defaults to
`git rev-parse --show-toplevel` of the current folder, not to the folder the fleet script lives in. Started
from the wrong folder - another worktree, the main checkout, the folder of a wrapper that sits elsewhere -
the fleet pushes that tree's application, runner and cases, and happily reports a green result for it.
Nothing in the run fails; only the provenance header shows the wrong worktree and branch.

Before the run, check where the shell is:

```powershell
git rev-parse --show-toplevel
git branch --show-current
```

If it is not the worktree that holds the change, change folder first, or name the tree explicitly with
`-Worktree <path>`. After the run, read the provenance header's `worktree` and `branch` lines before you
report the verdict.
