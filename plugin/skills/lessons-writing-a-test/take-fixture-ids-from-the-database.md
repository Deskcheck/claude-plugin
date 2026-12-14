---
agent_step: writing-a-test
last_verified: 2026-12-01
---

# Take an owner, period or document number from the database at run time, never a constant

A fixture that needed an owner and act numbers carried them as constants copied from the demo database
(owner 45, fixed act numbers). It passed there, and failed when the same cases ran against a copy of a
client's database, where those ids name other rows or none.

Fix: let the fixture find what it needs at run time - select the owner, the open period or the next free
document number from the database the run restores, by a business rule (an active owner, the period that
holds today) rather than by its id - or let the fixture create its own owner or document first and use
the id it gets back. A constant id is safe only for a row the project's own seed writes with that id.
