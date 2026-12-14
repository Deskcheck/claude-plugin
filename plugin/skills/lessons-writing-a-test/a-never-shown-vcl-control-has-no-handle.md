---
agent_step: writing-a-test
last_verified: 2026-09-23
---

# A VCL control that was never shown has no window handle: show it, then enumerate

`EnumChildWindows` with `GetClassName`, `GetWindowRect` and `IsWindowVisible` gives every windowed control's
real rectangle, exactly - a cheap way to settle a layout question without a catalogue. But a VCL control
that has never been visible has no handle at all and is simply absent from the list, so the first probe
looks like a failed lookup. A `TTabSheet`'s child controls are created only once that page has been shown.
Some controls get a handle eagerly (a lookup combo box appears with `Visible=False` long before the edit
beside it), so presence alone proves nothing.

Fix: bring the page, panel or record that shows the control on screen first, then enumerate. Win32 knows
nothing of the form designer's names: identify a control by class plus rectangle, and derive a panel's
origin from one control you know, then predict and check the others.
