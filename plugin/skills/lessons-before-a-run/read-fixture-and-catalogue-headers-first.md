---
agent_step: before-a-run
last_verified: 2026-09-20
---

# Read the headers of the fixture and catalogue you rely on before you spend a lane

A fixture's and a catalogue's comment headers are where earlier sessions wrote down what they measured:
which setting makes a form reachable at all, which data a dialog needs, which path brings a form on screen.
Measured: a fixture recorded that one setting was the only route to a form, and two later sessions each
spent fleet runs rediscovering exactly that. A catalogue with no `# fixture:` header was captured on the
bare seed data, so a run that needs other data finds a different form state than the one it expects.

Before a run, a capture or a check that explores a form, read the headers of every file it rests on: the
suite's `# fixture:`, that fixture's own header, and the catalogue's `# fixture:` and `# path:` lines.
Write what your run learns back into the same header, so the next session does not pay for it again.
