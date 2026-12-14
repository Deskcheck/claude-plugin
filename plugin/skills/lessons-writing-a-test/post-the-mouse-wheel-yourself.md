---
agent_step: writing-a-test
last_verified: 2026-09-04
---

# Post `WM_MOUSEWHEEL` yourself; `mouse_event` loses a negative wheel delta

From PowerShell, `[uint32]-120` throws ("Value was either too large or too small"), and even an `int`-typed
P/Invoke overload of `mouse_event` arrived as a scroll up: the form grew when it should have shrunk, which
reads exactly like "the zoom direction is inverted" - a product defect that is not one.

Fix: send the message yourself, assembled in C# through `Add-Type` so the negative short survives the shift:
`SendMessage(hwnd, WM_MOUSEWHEEL, (delta << 16) | MK_CONTROL, (y << 16) | (x & 0xFFFF))`.
