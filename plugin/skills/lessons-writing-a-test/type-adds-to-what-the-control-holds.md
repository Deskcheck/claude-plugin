---
agent_step: writing-a-test
last_verified: 2026-10-29
---

# `type` adds to what the control holds: empty it first

`type` clicks into the control and types; it never clears it (format v1), by design, since a shared-state
suite carries its state from case to case. A case that searched twice in one field searched for both
strings joined and found nothing, which read as a broken search. `Ctrl+A` alone is not enough either: in
the DelphiDemo sample it left the old text in front of the typed text (`BeforeAfter`). The reason is that `type`
clicks the control first, and that click drops the selection `Ctrl+A` made: only the `Delete` between them empties
the field (a wizard's group field read `Deskcheck Fixturex` after `Ctrl+A` and `type` alone). A selection made with
`Home`, `End` and `Shift` goes the same way: the click drops it.

A date edit (a DevExpress `TcxDateEdit`) ignores `Ctrl+A` altogether, so `Delete` has nothing selected to remove.
Empty it with `End` and then `Backspace`, one line per character of the text it holds, or with `Home`, `Shift+End` and
`Delete`.

Fix: empty the field first - with the application's own clear button where it has one, or with one `clear` line
(from version 0.1.5 on), which presses `Backspace` once per character and then checks that the field is empty:

```case
clear EditDialog edtValue
type EditDialog edtValue "After"
```

With an older version, as the sample's `edit-dialog-roundtrip` case does:

```case
key EditDialog Ctrl+A
key EditDialog Delete
type EditDialog edtValue "After"
```
