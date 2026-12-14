---
agent_step: writing-a-test
last_verified: 2026-09-22
---

# Take a new assertion's sizes from the committed catalogues before you book a capture

The committed `<Form>.catalog` files are measurements: window sizes and every control's rectangle. A new
case's expected sizes can often be derived from them for nothing, where a capture costs a lane. Measured:
a handover priced a batch of cases that asserted footer and sidebar sizes as a capture trip; every number
came out of the committed catalogues instead, and every one of those cases went green on its second run.

One VCL rule made it work: a hidden `alBottom` or `alTop` panel's catalogued width is its designed width
and means nothing; once shown, VCL re-aligns it to the form's client width (the window width minus the
frame, 16 px on those forms). Read the catalogue first, and book a capture only for what it does not hold.
