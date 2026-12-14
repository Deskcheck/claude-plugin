---
agent_step: windows-shell
last_verified: 2026-10-07
---

# Never search from a drive root or the user-profile root

`find /`, `find C:/` or `grep -r` from a drive root or the user-profile root hits the tool's time-out, and
one such `grep` held 13.4 million handles and inflated the kernel paged pool, which slowed every process on
the machine (see [when every session slows](when-every-session-slows-check-the-paged-pool.md)).

Fix: name the narrowest folder first, and prefer the agent's Grep and Glob tools.
