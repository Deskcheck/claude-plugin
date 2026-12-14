---
agent_step: writing-a-test
last_verified: 2026-09-04
---

# Aim a Ctrl+wheel gesture at the form's background, never at a grid

`TCustomForm.MouseWheelHandler` offers the wheel to the active control first, and grids, list boxes and
memos claim it. So Ctrl+wheel over a data grid never reaches a form-level zoom handler: the form does not
zoom, which reads as a broken zoom. It is ordinary VCL, not a defect.

Fix: point a wheel gesture at the form's own background, and reject a point whose control is one of the
scrolling classes before you send it.
