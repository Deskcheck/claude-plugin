---
agent_step: writing-a-test
last_verified: 2026-10-15
---

# Where a command has a button and a shortcut, cover both

A case that reaches a command by its keyboard shortcut proves the shortcut, not the button: a broken button
hides behind a green shortcut case, and the other way round.

Fix: write both without being asked. Put the shortcut in the long end-to-end case (it needs no catalogue
entry and survives a layout change) and the button in a short separate case, or a step, on the same form.
