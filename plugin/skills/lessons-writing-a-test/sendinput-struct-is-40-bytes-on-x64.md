---
agent_step: writing-a-test
last_verified: 2026-09-15
---

# Declare `SendInput`'s `INPUT` struct so that it is 40 bytes on x64

`INPUT` is 40 bytes on x64 and 28 on x86. A hand-sized `[StructLayout(LayoutKind.Explicit, Size=28)]`
makes `SendInput` return 0 accepted events with `GetLastError` 87 (`ERROR_INVALID_PARAMETER`), which looks
exactly like input blocked by a sandbox or by UIPI and sends you hunting for a block that is not there.

Fix: declare the documented shape - `INPUT { uint type; <union> }` with `MOUSEINPUT`, `KEYBDINPUT` and
`HARDWAREINPUT` at `FieldOffset(0)` of the union and `IntPtr dwExtraInfo` - and let `Marshal.SizeOf`
compute the size you pass. Windows PowerShell 5.1's `Add-Type` compiles C# 5: no `out _` discards.
