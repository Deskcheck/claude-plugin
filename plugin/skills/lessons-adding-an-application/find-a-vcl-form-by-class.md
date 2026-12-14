---
agent_step: adding-an-application
last_verified: 2026-09-06
---

# Find a VCL application's form by its class, never by `MainWindowHandle` or its caption

For a VCL application `Process.MainWindowHandle` is often the hidden `TApplication` window: titled like the
application, 0x0 in size, with no children. Capturing or enumerating it yields nothing and looks like "the
application did not start". And a Delphi exception dialog (class `#32770`) carries the same caption as the
main form, so a match by title can pick the dialog and send clicks to a window you are not looking at.

When you probe a VCL application by hand, enumerate the process's top-level windows and take the one whose
class is the form's class (`TMainForm`, for example) with a non-zero rectangle and children. Dismiss and log
an unexpected dialog first: its static text is often the real error (an access violation).
