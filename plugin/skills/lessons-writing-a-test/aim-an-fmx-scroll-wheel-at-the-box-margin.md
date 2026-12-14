---
agent_step: writing-a-test
last_verified: 2026-11-12
---

# Aim a `wheel` on an FMX scroll box at its own margin, not its scroll bar or a child

Measured on fleet lanes with a `TVertScrollBox` that holds a column of buttons:

- Six `wheel ... Down` notches with the pointer over the box's vertical scroll bar scrolled nothing.
- The same six notches at the box's left margin (inside the box, left of its children) scrolled it 144 of its
  152 pixels: one notch is 24 pixels at 100 %, so seven notches reach the end (read with `scrollY`, DIP 1.12).
- At the box's centre the action was refused before any notch: `locate` answered the child button under the
  pointer, not the box the `wheel` line names.

So aim the `wheel` with `@ dx,dy` at a point that belongs to the box itself, neither a child nor the scroll
bar (a margin), and assert the result on the revealed child's `visible`, not on a picture.

Not measured: whether FMX drops the notch inside the style's scroll bar or never routes it there.
