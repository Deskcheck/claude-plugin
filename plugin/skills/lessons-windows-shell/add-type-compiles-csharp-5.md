---
agent_step: windows-shell
last_verified: 2026-10-20
---

# Add-Type in Windows PowerShell 5.1 compiles C# 5

`Add-Type -TypeDefinition` in Windows PowerShell 5.1 uses the old C# compiler, so newer syntax fails:
`int.TryParse(s, out _)` gives "The name '_' does not exist in the current context" (measured 2026-10-20).
Interpolated strings, `out var`, expression-bodied members and tuples fail the same way.

Fix: write C# 5 in an `Add-Type` block: declare the `out` variable first, use `string.Format`, and write full
method bodies.
