---
agent_step: adding-an-application
last_verified: 2026-10-17
---

# Pin random or rotating UI content in the test build

A window that shows a randomly picked text (a welcome line, a tip of the day) or a banner that comes and goes
gives a different control set on different starts. A fleet `check` then reports entries as `no longer found`
on a build that did not change, and no catalogue of that window stays clean.

Make the test build deterministic under the `DESKCHECK` define (for example, always pick the first welcome
text). A define is per project: in a multi-project solution add it to every project whose code you change,
or the `#if DESKCHECK` branch silently never compiles in. Then recapture and `check` the form until it
reports nothing stale or lost; do not hand-edit the catalogue around the noise.
