---
agent_step: writing-a-test
last_verified: 2026-08-28
---

# Check the foreground before every injected click, and throw when it is wrong

`SetForegroundWindow` loses whenever another process owns the foreground (the developer's terminal or
editor), and it fails silently: every later click goes to whatever is in front, into the developer's own
work, and the run reads as "the application ignored the click" - a wrong conclusion about the application.
`SetCursorPos` can also silently do nothing: it returns success, `GetCursorPos` still reports the previous
point, and three "different" clicks hit the same spot.

Fix: after foregrounding, compare `GetForegroundWindow()` with the target handle, retry, and throw if it
never wins; compare `GetCursorPos` after every `SetCursorPos`. Better, drive without foreground or cursor
where the control allows it: `PostMessage` of `WM_LBUTTONDOWN`/`WM_LBUTTONUP` to the control's own handle in
its client coordinates, `BM_CLICK` on a plain button, `PostMessage(WM_COMMAND, <menu item id>)` for a main
menu item. A VCL `TSpeedButton` has no handle: post the click to its parent at the button's client point.
