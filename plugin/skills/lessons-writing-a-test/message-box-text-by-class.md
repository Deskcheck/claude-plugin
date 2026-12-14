---
agent_step: writing-a-test
last_verified: 2026-11-15
---

# Read a message box by its window class: a VCL message form hides its text, a `#32770` shows it

Driving or probing a Delphi VCL application from outside its process, two kinds of box come up and need two
techniques. `ShowMessage` and `MessageDlg` raise a `TMessageForm` whose text sits in a `TLabel`, a graphic
control with no window handle: `EnumChildWindows` never lists it and `WM_GETTEXT` returns nothing, so a
script that asserts the wording reports a false failure. `Application.MessageBox` raises a native `#32770`
whose text is in `Static` children and can be read. A script that waits only for `TMessageForm` walks
straight past a `#32770` confirmation and lets it take its default.

Fix: wait for both classes. For a `TMessageForm`, assert the class and the button set, take a picture and
read the wording off it; for a `#32770`, read its `Static` children. In a case the Delphi adapter reads both: a
VCL message form's labels and a `#32770`'s `Static` children (DIP 1.6 `frontDialog.text`), so a `messages`
fragment decides either; a `#32770` entry without a fragment is matched on its size as well (new-test-case,
"Messages").

The size has a limit. A box matches an entry within 8 px on each axis, and the runner refuses a `messages` file
whose two entries of one class and buttons differ by 16 px or less on both axes, because one live box would match
both. Two confirmations with the same buttons whose windows are 19 px and 1 px apart pass by 3 px, and the width of
one of them follows the path it names, so a longer path on another machine breaks both. Give such boxes a fragment
each, where neither contains the other: they are then told apart whatever their sizes. Only an adapter that does not
send a `#32770`'s text leaves the size to decide.

A Windows task dialog is the third kind: `MessageDlg` and `ShowMessage` of a Delphi application raise one on Windows
Vista and later, with no `Button` children, so a script that lists buttons finds none. The Delphi and UIA adapters read
it through UI Automation. One with only text and buttons with ids 1 to 7 is a message box, named in `messages` and
answered like the others; one with a command link, radio buttons, a verification check box, a progress bar, a hyperlink, an edit, a document, a combo
box, a list, a grid or a table is not, and no entry can name it (the case can assert its title with `assert dialog title`). A box that changes kind, a classic one that becomes a
task dialog, has another size: capture its `messages` entry again, and give it a text fragment so the size does not
decide.
