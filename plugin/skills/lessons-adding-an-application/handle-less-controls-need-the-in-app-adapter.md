---
agent_step: adding-an-application
last_verified: 2026-08-27
---

# A `TSpeedButton` has no window handle: only the in-app adapter sees it

A `TSpeedButton`, `TLabel` or any other `TGraphicControl` is drawn by its parent and has no HWND:
`EnumChildWindows` does not list it, UIA does not see it, and it has no caption to read from outside. An
application whose navigation is speed buttons looks almost empty to the UIA adapter.

Use the in-app Delphi adapter, which reports such controls by `Name`. When you have to reach one from outside
in a probe, post the click to its parent at the control's client point (the VCL routes it by position), act
through its keyboard shortcut, or, with `ShowHint` on, hover it and read the hint from the `THintWindow` (the
hint is not always the caption).
