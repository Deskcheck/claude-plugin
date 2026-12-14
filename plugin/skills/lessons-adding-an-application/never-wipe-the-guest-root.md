---
agent_step: adding-an-application
last_verified: 2026-09-06
---

# Never wipe the guest root: it holds files no push carries

The guest root holds more than what a run pushes: the database seed the guest's settings name, the guest's
own `deskcheck.local.toml`, the golden image's `golden.json`, and evidence folders. None is in any push plan,
so a cleanup that deletes the root wholesale bricks every run on that lane, and on every clone if it happens
before the golden image is sealed.

Clear only named destinations: the fleet's push already clears each tree it mirrors before copying, so a file
a branch deleted does not survive. When you prepare a guest by hand, delete files by name, and list the
root's machine-resident files in the project's notes.
