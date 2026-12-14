---
agent_step: writing-a-test
last_verified: 2026-12-06
---

# Read a date edit's calendar open or closed by its `header@` entry

A rule such as "Escape on an open calendar closes only the calendar, not the form" needs a case to say
whether the calendar is open. There is no `open` property on a DevExpress date edit, and reading the edit's
text proves nothing (Escape leaves the value as it was either way), so the rule looked uncaseable.

The calendar's cells (`header@<edit>`, `prev@`, `next@`, `day<N>@` ...) are listed by the adapter only while
the calendar is open. Their presence is the reading:

```
click <Form> button0@<edit>
assert control <Form>.header@<edit>.present == true
key <Form> Escape
assert control <Form>.header@<edit>.present == false
```

- Trust `== true`; pair every `== false` with an `== true` on the same `header@<edit>` in the same case.
  `false` only says no such cell is listed: a misspelled or unnamed edit, an edit of another form, or a
  calendar the adapter cannot read at that moment reads `false` too. A "never opened" check proves
  something only when the same name is also read open in the case.
- Written after the closing action, the closed read waits in the assertion retry window: no `pause`.
- The assertion needs no catalogue entry for `header@<edit>`; only `button0@<edit>`, which the case clicks,
  must be catalogued.
- A `TcxDBDateEdit` reads the same as a `TcxDateEdit`.
- Both supported DevExpress generations read the open calendar. On the 2009 generation (build 47) the
  header is `< month > < year >` by default: `header@` is the month name alone and `headerYear@` the year,
  so a case that asserts the header's text names the part it means.
- `assert window <Form>.shown == true` after the Escape passes on its first look, so it does not prove the
  form stays open when the form closes a moment later. On a form that closes on Escape, follow it with an
  action on the form (a click the form must take), which fails when the form is gone.
- An empty masked date edit that keeps the focus reads its blank mask template (`"  .  .    "` for
  dd.mm.yyyy), not `""`: move the focus (Tab) before asserting its text.
