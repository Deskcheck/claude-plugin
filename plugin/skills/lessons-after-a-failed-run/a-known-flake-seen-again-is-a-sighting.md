---
agent_step: after-a-failed-run
last_verified: 2026-09-28
---

# A known flake seen again is one more sighting on its existing item, never a new item

A one-off environment flake is not worth fixing; the same flake seen five times is. Only a count shows the
difference, and a new item per occurrence scatters it until nobody sees the pattern.

Fix: before you write up a red that turned out to be the environment (a window over the application, a
focus thief, a Hyper-V fault, a claim race), look in the project's backlog or follow-ups for an item that
already describes it. If there is one, add to it: raise its `Sightings: <n>` count and add the date, the
lane and the run id. Add a `Sightings:` line to a one-sighting item the first time it recurs. Re-run the
affected suite to show the build itself is green, and report both runs. Only an unknown failure gets a new
item. Writing to the backlog is a change to the project's files: follow its rules for who edits it.
