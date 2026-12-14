---
agent_step: writing-a-test
last_verified: 2026-09-01
---

# Capture a catalogue at the window size a run meets: the size check is exact

A catalogue's positions are valid only at its `# window:` size, and a run compares the live window with it
exactly - 2 px refuses: `live window <Form> (1256x703): expected the catalogued window size 1258x707`. A
form captured while dragged wider or maximised puts every right- or bottom-anchored control somewhere else
at replay. The size can also come from the application's stored state: a form that remembers its size or
zoom per user (in its database or settings) opens at the stored size, so a capture taken on a working copy
records a state no run ever meets.

Fix: capture through the fleet, or after the run's own preparation (the restored seed and the fixture), and
never resize the form by hand first. Do not "fix" a size refusal by emptying the stored sizes: the other
catalogues were captured with them applied, and they would all shift instead.
