---
agent_step: windows-shell
last_verified: 2026-09-26
---

# A test that loads a keyboard layout must unload it

A test fixture loaded a German layout with `LoadKeyboardLayout` and never unloaded it. The layout was not
activated, but it stayed in the session's layout list (the language switcher) until sign-out, on the
developer's own desktop.

Fix: at the end of the test run, unload every layout the fixture loaded that was not already in the session's
list (`GetKeyboardLayoutList` before, `UnloadKeyboardLayout` after).
