---
agent_step: writing-a-test
last_verified: 2026-10-15
---

# To measure a control, assert a deliberately wrong size once, then write the true one

A size you cannot read from a catalogue does not have to be guessed or captured. An assertion that is
certain to fail, such as `assert control <Form>.<Control>.size == "0x0"`, fails with the true size in
`report.txt` and a full-screen failure picture. Put the measured value back as the assertion, and run again.

The wrong value is a measurement, never a test: it must not be committed, and the run that measured it is
not a verdict. For a picture alone, use `shot`.
