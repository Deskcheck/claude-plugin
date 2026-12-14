---
agent_step: windows-shell
last_verified: 2026-09-10
---

# Index a CIM result explicitly before you use it

A CIM query can return one object or several; a script that passes the result on as if it were one object
failed with "Cannot convert ... Parameter name: className", which reads like a namespace bug, not an arity
one.

Fix: wrap the result and index it: `@(Get-CimInstance ...)[0]`, after checking the count.
