---
agent_step: writing-a-test
last_verified: 2026-10-26
---

# A `shot` settles its pixels, not the handler: put a waiting action before it

A `shot` files its picture once two captures 200 ms apart agree, for up to 2 s, the rule a `look` settles
by. Still pixels are not a finished handler: while a click's handler runs on the UI thread the form does not
repaint, so two captures agree on the form before its grids refresh. One picture showed a stock of 1000 and
an empty history while the `assert sql` lines after it rightly read 999 and the new history row. Neither was
wrong - they are different instants - but a reviewer reading the picture sees a defect. Something that
animates for longer than 2 s is filed as last captured.

Fix: when a picture must show the settled state, put an action in front of it that cannot complete until
the handler has returned - for an in-app adapter that answers on the application's UI thread, a harmless
click on the same form - or take a `look`, which compares against a baseline. Otherwise caption the
`shot` as the instant it is.
