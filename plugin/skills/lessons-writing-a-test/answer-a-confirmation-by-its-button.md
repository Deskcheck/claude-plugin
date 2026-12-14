---
agent_step: writing-a-test
last_verified: 2026-09-25
---

# Answer a confirmation by pressing its button, never by Enter or a point read off a picture

Enter presses whatever button has the focus, which is not always the one you mean: on a Yes/No box whose
default is the second button it is No, and once Enter left a confirmation standing because the box had lost
its default-button focus. A click at a coordinate measured from a screenshot lands on whatever is underneath
once the box has gone: it opened another form, and every later step started from a stray modal.

Fix: find the box by its class, press the button by its control id (the lesson on dialog buttons) and check
that the box is gone. In a case, write `answer <message> <role>`; `dismiss` presses Enter and is for
one-button messages only.
