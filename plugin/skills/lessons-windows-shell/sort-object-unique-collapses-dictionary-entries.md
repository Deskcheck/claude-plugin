---
agent_step: windows-shell
last_verified: 2026-10-20
---

# Sort-Object -Unique collapses an ordered dictionary's entries into one

`$d.GetEnumerator() | Sort-Object -Unique` on an ordered dictionary of three keys returned one entry
(measured 2026-10-20): the cmdlet cannot see the entries' keys, so it treats them all as equal.

Fix: convert the entries to `[pscustomobject]` with named properties first, and sort or de-duplicate on a named
property (`Sort-Object -Property Key -Unique`).
