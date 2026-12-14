---
agent_step: windows-shell
last_verified: 2026-10-20
---

# Protect an array with the unary comma or with @(), not both

A function that returns `, $rows` (to keep the array intact) and is then wrapped again in `@()` by its caller
counts an empty result as one row (measured 2026-10-20). In the same way, `-ArgumentList (, $x), $y` wraps
`$x` a second time: the script block receives one element that is the whole list (measured 2026-10-20);
`(, $x)` was right only while it was the single argument. A command that accepts an array (`Test-Path`,
`Remove-Item`) hides the mistake by half working.

Fix: use one of the two. With several arguments, write `-ArgumentList $x, $y`.
