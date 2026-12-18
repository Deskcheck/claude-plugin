---
agent_step: writing-a-test
last_verified: 2026-12-16
---

# Assert a list only after it has loaded

An assertion holds when its value turns up at any moment of its retry window
([An assertion is judged where it is written](an-assertion-is-judged-where-it-is-written.md)). A list that is still
loading while the case filters it passes through several counts on its way to the final one, and an assertion
passes on any of them. In a cold-install dry run, a case typed into an application's filter box and asserted the
count of the filtered list; the same case with a wrong count, run to prove the assertion is real, failed on the
desktop as it should and passed on a lane: there the list was still filling after the filter, and the wrong count
was one of the counts it passed through. A case that passes with a wrong value proves nothing: while the wrong
twin can pass, a green right case is no proof either.

Fix: let the list finish loading before the action that changes it, so the assertion reads only the final count,
and take the wrong twin failing on a lane as the proof: no run has shown yet that a wait alone is enough. When the
application keeps a control disabled while it loads, wait for that control:

```case
window MainWindow
wait MainWindow.filteringTextBox enabled
type MainWindow filteringTextBox "notepad"
assert content MainWindow.list.count == 1
```

When the application shows the end of the load some other way (a status text, a button it enables last), wait
for that. Not an assertion on the list (an assertion is not a wait, and its retry window of a few seconds is shorter
than the loads the cold-install runs measured, 12 s and more) and not `pause`. And run the wrong twin on a lane too, not only on
the desktop: a lane is slower, and a list that settles at once on the desktop may still move there.
