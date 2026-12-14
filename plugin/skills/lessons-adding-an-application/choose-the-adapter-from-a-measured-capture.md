---
agent_step: adding-an-application
last_verified: 2026-10-18
---

# Choose UIA or an in-app adapter from a capture measured on the fleet, not from the toolkit's name

The UIA adapter runs in the runner's process and reads the application from outside: it needs nothing from
the application. An in-app adapter (Delphi VCL, WPF) is compiled into a test build: it needs the source, and
it sees what UIA cannot. Which one an application needs shows only when you look: one WPF application looked
fine until its ribbon's page content turned out to be absent from UIA altogether.

Before you design anything, build the application, write a catalogue declaration for its main window and a
few key dialogs, and capture them in a lane (`catalogue <Form>` with the uia adapter):

```powershell
deskcheck-fleet -Arguments 'catalogue <FormName>'
```

Read the `skipped (ambiguous)` and `skipped:` lines and compare the catalogue with what the form shows. For a
toolkit the runner has not met yet, expect gaps there first (predicted, not measured): Electron may need
Chromium's renderer accessibility switched on, Java Swing needs the Java Access Bridge, a Win32 dialog's
controls carry digit resource ids (treated as absent), and a Scintilla editor's text may not be in UIA.
