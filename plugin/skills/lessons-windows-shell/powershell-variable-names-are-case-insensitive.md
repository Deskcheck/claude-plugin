---
agent_step: windows-shell
last_verified: 2026-10-20
---

# PowerShell variable names are case-insensitive

`$Oe` and `$oe` are one variable (measured 2026-10-20), so a new top-level variable in one dot-sourced script
can silently overwrite another script's variable that differs only in case, for example an upper-case and a
lower-case umlaut constant.

Fix: give script-scope variables in dot-sourced files distinct names (a prefix per file), and grep
case-insensitively (`grep -i`) for a name before you add it.
