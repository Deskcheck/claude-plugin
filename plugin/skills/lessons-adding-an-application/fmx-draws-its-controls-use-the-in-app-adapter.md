---
agent_step: adding-an-application
last_verified: 2026-11-01
---

# FMX draws its own controls: UI Automation sees one empty window, use the in-app FMX adapter

A Delphi FireMonkey (FMX) application paints every control itself into one window per form. UI Automation on
Windows lists that window and no children, so the UIA adapter finds no button, edit or grid, and a catalogue
capture comes back almost empty. It is how FMX works, not a broken build.

Use the in-app FMX adapter, `adapters/delphi-fmx` (its README is the guide):

- Compile it into a test build only: the `DESKCHECK` define, and `Deskcheck.Fmx` last in the `.dpr` `uses`,
  inside `{$IFDEF DESKCHECK}`, with `adapters/delphi-vcl` on the search path too (the shared listener lives
  there).
- `adapter = "http-loopback"` in `deskcheck.toml`; there is no FMX adapter value. The window id is the form's
  `Name`, and the Runner finds the form by its window class `FMT<id>` (FMX registers `FM` + the class name).
- Name every control a case touches: the adapter names a control by its component `Name` only.
- Plan for touch before the first case: FMX raises `OnTap` and `OnGesture` from touch only, never from a mouse
  click (see the writing-a-test lesson on `OnTap`).

On Windows the FMX message box of `TDialogService.MessageDialog` in its default mode is a native `#32770` box,
not an FMX form: register it in `messages` by that class. Only the async mode draws an FMX form.
