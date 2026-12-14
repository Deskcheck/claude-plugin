---
agent_step: writing-a-test
last_verified: 2026-09-24
---

# Catalogue a panel whose buttons depend on the data in the state the case meets

In a VCL panel of top-aligned (`alTop`) buttons, a hidden button takes no space, so the visible ones stack:
one more visible button above the target moves it, and every catalogued point below it, down by one button
height. A catalogue is a snapshot of one visible set, not a layout. Measured: a panel showed 4 buttons for a
record without an order and 9 with one, so after an earlier case created an order the catalogued point of
"open document" was "print": the case opened no file and left a print dialog behind to wedge the next case,
which reads as a product failure.

Fix: catalogue such a panel in the state the case meets, or capture one catalogue mode per state. A miss of
N button heights is a reflow, not a coordinate error: count the buttons on the failure picture against the
catalogue's `hidden` marks, and do not assume the offset is one slot (one was two).
