---
agent_step: writing-a-test
last_verified: 2026-09-04
---

# Send a VCL shortcut as a held chord: VCL reads the modifiers when it processes the key

A VCL form reads the modifier state when it processes the key, not when the key was posted. Send `Ctrl+Z` to
a form that is still loading its data and Ctrl is already up again by the time the form reaches the letter:
the shortcut does not match, intermittently. A rapid "press all at once" chord also drops Alt, so a handler
that compares `Shift = [ssCtrl, ssAlt]` never matches.

Fix: press the modifiers, let them settle, press the key, then release in reverse order; hold the modifiers
down across a `SendMessageTimeout(hwnd, WM_NULL, ...)` so the target has processed the key before they go
up. The target must hold the foreground for all of it.
