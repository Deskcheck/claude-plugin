---
agent_step: writing-a-test
last_verified: 2026-10-11
---

# End a case with an action on the form underneath, never with a close key and `window`

`window X` passes as soon as X is on screen and stable - also while a closing modal child still sits on it
after `key <Child> Alt+F4` or Esc. A form whose handler pumps messages acts on that key seconds later. The
next case's first action then meets the child in front and fails with "unexpected window ... not on the
interruption allow-list", so the failure lands in the wrong case. An action on X in the same case does wait
for the child to go. A click on the child proves nothing either: its target confirmation can answer in
2 ms while the input is still queued.

Fix: after closing a child, act on the form underneath in the same case - a harmless click on one of its
controls - or walk all the way back to the main form, before the assertions.
