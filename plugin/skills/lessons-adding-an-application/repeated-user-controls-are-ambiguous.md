---
agent_step: adding-an-application
last_verified: 2026-10-15
---

# Controls repeated by a user control are left out as ambiguous: count them instead

A form that repeats one user control (one row per hotkey, one card per item) gives every copy the same inner
names. The capture cannot set them apart and lists them as `skipped (ambiguous): <chain>`, so no case can act
on one of them by name.

Do not invent names for them. Assert what the form holds with `assert shape <Form>.<kind> == <n>` (how many
controls of one kind), and if a case must act on one copy, ask whether the test build can give each copy a
unique name under the `DESKCHECK` define.
