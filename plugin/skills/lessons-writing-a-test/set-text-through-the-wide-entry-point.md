---
agent_step: writing-a-test
last_verified: 2026-09-27
---

# Set a control's text with `SendMessageW`; the ANSI entry point cuts it after one letter

`WM_SETTEXT` through the ANSI `SendMessage` with a .NET string (UTF-16) stops at the first zero byte, so
`"GUI pass"` arrives as `"G"`. The symptom is typed text that arrives as its first letter only, which looks
like the control truncating input.

Fix: declare and call `SendMessageW` (`CharSet = CharSet.Unicode`) for every message that carries text.
