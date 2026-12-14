---
agent_step: writing-a-test
last_verified: 2026-09-23
---

# A refusal that names another catalogue file is about that file: every catalogue is read first

Before a capture, a check or a run drives anything, the runner reads every file in the catalogues folder,
and a malformed one (a broken header, a misspelled declaration, two files claiming one form and mode, two
modes of one form at one window size) refuses the whole load. The refusal names whichever file it hit, not
the one you are capturing, so it reads like an unrelated fault: several unrelated captures once died naming
the same file.

Fix: when a capture or run is refused naming a catalogue you did not touch, fix or remove that file first
(it is usually a declaration someone left half-written), then capture again. Keep a header you wrote for a
capture that turned out impossible out of the folder rather than leaving it to block the others.
