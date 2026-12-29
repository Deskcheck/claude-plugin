---
agent_step: writing-a-test
last_verified: 2026-11-23
---

# Read a form's close handler before you write a case that closes it, and plan its message

A message raised inside a form's close handler (a "no records" notice the empty seed triggers on every run)
stands in front after the close and holds up whatever the form does after the handler. While it stays in front,
a setting the form stores after the message reads as never written, which looks exactly like a product defect.
Whether the runner notices the box depends on where the assertions stand and on the box (format v1,
`interruptions`):

- Assertions written between two actions: nothing looks before them, so they read the form under the box. The
  look before the next action then judges the box (a `dismiss` or an `answer` takes no look: it answers the box
  itself).
- Assertions after the last action: the run looks at what stands in front before them, unless one of them reads a
  `message` or an `inputquery`. With nothing in front, it waits for the application's main thread to answer and
  looks once more (format v1, `interruptions`; a run that cannot confirm the application's controls does not wait). A box up by then is judged. Unless it is allow-listed (below), a VCL
  `TMessageForm` fails the case there, and a Windows message box (`#32770`) is set aside: it is not judged, it
  stays in front, and the assertions read the form under it. `Application.MessageBox` is one, and so are
  `ShowMessage` and `MessageDlg` on Vista and later, which Delphi shows as a task dialog. They are a
  `TMessageForm` instead when the application has no common-controls 6 manifest (runtime themes off), applies a
  VCL style, or sets `UseLatestCommonDialogs` to false.

An `interruptions` entry dismisses an allow-listed box when the interruption watch looks (format v1,
`interruptions`, says when it does), but it is a standing permission every suite inherits, and the watch does
not look before assertions written between two actions.

Fix: before you write a case that closes a form, read the form's close handlers (`OnClose`, `OnCloseQuery`)
for `ShowMessage`, `MessageDlg` and `Application.MessageBox`. For each one, write `dismiss <name>` (one
button) or `answer <name> <role>` right after the close line, before any assertion on the form below it: an
assertion is judged where it is written, after the actions above it, so the message is answered before those
assertions read the form (a `dismiss` or `answer` waits for a message that comes up late). Only the
`assert message` lines (`current`, `current.default`) belong between the close and the answer, to state the
message; any other assertion there reads the form under the box, and if it fails the case stops before the
answer runs. A sweep of the handlers finds them all in minutes; meeting them one run at a time costs a fleet
run each.

```case
key EditDialog Alt+F4
dismiss no-records
window MainWindow
```
