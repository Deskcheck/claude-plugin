---
agent_step: adding-an-application
last_verified: 2026-10-15
---

# Items of a drop-down that have no names are reached with keys

The items of a tool strip's drop-down menu came through UIA without names, so a case cannot click one. Open
the drop-down with a click on its button, then press `key <Form> Down` as many times as the item's position
and `key <Form> Enter`.

Count the position on the lane, in the pinned UI language, and assert the window the item opens right after,
so a menu that gains an item fails at the right line instead of opening something else.
