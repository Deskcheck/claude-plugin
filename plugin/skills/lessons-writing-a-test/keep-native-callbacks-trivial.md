---
agent_step: writing-a-test
last_verified: 2026-09-06
---

# Do nothing inside a native window-enumeration callback but collect the handle

A PowerShell scriptblock cast to an `EnumWindows` or `EnumChildWindows` callback cannot reliably call script
functions: the enumeration aborts midway with no error, and the caller reads the short list as "no such
window" - two diagnostics lied that way. Output written inside a callback never reaches the pipeline either.

Fix: inside the callback do nothing but `$list.Add($h)`; call `GetClassName`, `GetWindowText` and the rest
after the enumeration returns, or put the whole walk in C# through `Add-Type` and return a `List<string>`.
