---
agent_step: writing-a-test
last_verified: 2026-09-20
---

# Put a proven hand-driving script into the repository, not a personal folder

A probe or driving script that was proven and then left in a personal folder, "offered" for the repository,
went unanswered twice; later a committed plan had to point at that untracked folder, and nobody else could
reproduce it.

Fix: when a script that drives, probes or measures the application is proven, propose its place in the
project's repository beside the test tooling (the project's notes may name it) instead of leaving it
behind, and make it stop writing beside itself: its output goes to a temporary or run folder. Committing is
still the developer's call.
