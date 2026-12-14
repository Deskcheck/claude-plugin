---
agent_step: windows-shell
last_verified: 2026-10-16
---

# Size a repository folder with git ls-files, never du

`du` counts ignored build output and caches, so its figure leads to wrong advice about what to delete or move.

Fix: sum the sizes of the tracked files: `git ls-files -z <folder> | xargs -0 stat -c %s | awk '{s+=$1} END {print s}'`
from Git Bash, or `git ls-files <folder> | Get-Item | Measure-Object Length -Sum` from PowerShell.
