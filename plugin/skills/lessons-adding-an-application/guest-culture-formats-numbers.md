---
agent_step: adding-an-application
last_verified: 2026-10-15
---

# The guest's regional format decides how numbers look: assert what the guest writes

A number the application shows is formatted by the culture it runs under. A WinForms numeric field in a lane
VM read `5,0`, not `5.0`, because of the guest's regional format; an assertion written from a developer's
machine with another format fails on a correct application. Your own scripts have the same trap: under a
comma-decimal culture `[math]::Round(123.28, 1).ToString()` gives `123,3`, which breaks a comma-separated
file of measurements.

Treat the guest's regional format as part of the golden image (pin it there, and note it in the project's
notes), take expected values from what a lane run shows, and format your own numbers with
`[cultureinfo]::InvariantCulture`.
