---
agent_step: before-a-run
last_verified: 2026-10-19
---

# Send every GUI action to the fleet, not only the gate: dumps, demos and one-off launches too

While the machine has a fleet readiness record, anything that opens a window or takes focus belongs in a
lane: a run, a recording, a catalogue capture, a check, a raw UI Automation dump, a sample or test
application started just to look at it. On the developer's PC each of these steals focus and seizes the
mouse and keyboard while they work in another window, and several agent sessions may share that PC.
Building, unit tests and reading code stay on the host.

A fleet run needs no permission from the test author: the lanes exist so that nobody has to be asked.
A run on the developer's own desktop happens only when they ask for it, or when the lane really cannot
answer the question (something about their own display, locale or monitors) - then say why and ask first;
the host rule asks them on the desktop call itself.

When a GUI step seems to need the desktop, look first for the fleet form of it (for a capture,
`deskcheck-fleet -Arguments 'catalogue <FormName>'` with a `# path:` that reaches the form).
