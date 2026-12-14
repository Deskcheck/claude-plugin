---
agent_step: writing-a-test
last_verified: 2026-10-11
---

# Catch a crash that surfaces late with an assertion on what the handler does last, not with `shot` lines

A handler that pumps messages can raise its exception dialog seconds after the action that started it. A
case meant to show that crash passed with ten `shot` lines after the action, where three had once caught the
dialog: a `shot` waits for nothing and judges nothing.

Fix: end the case on an assertion about what the handler does last, such as
`assert control <Form>.<Control>.visible == true` for the control it shows at the end. An assertion retries
for up to 15 s, and the raise skips that line, so the case fails as declared with the dialog on its failure
picture. A crash case that passes is the sign that it closed too early.
