---
agent_step: writing-a-test
last_verified: 2026-10-16
---

# Move the focus for real to fire a VCL `OnExit`

`OnExit` comes from `WM_KILLFOCUS` on the control being left. Sending `WM_SETFOCUS` to the next control does
not fire it, so a validation or a save written in `OnExit` never runs, and the value looks lost or the
refusal never comes.

Fix: move the focus the way a user does - Tab, or a click on the next control. In a case, end the field
with `key <Form> Tab` or a `click` on the next control before the line that relies on what `OnExit` does.
