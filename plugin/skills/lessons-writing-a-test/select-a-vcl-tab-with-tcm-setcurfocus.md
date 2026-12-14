---
agent_step: writing-a-test
last_verified: 2026-09-06
---

# Select a VCL page-control tab with `TCM_SETCURFOCUS`, not a click or `TCM_SETCURSEL`

At the tab-header pixels of a VCL `TPageControl`, `WindowFromPoint` returned the form, so a synthesised
click at a header never selected the tab. `TCM_SETCURSEL` moves the highlight and nothing else: the page's
controls never get handles. `TCM_GETITEMRECT` is a blocking `SendMessage` that never returned.

Fix: send `TCM_SETCURFOCUS` (0x1330) to the tab control. It raises `TCN_SELCHANGING` and `TCN_SELCHANGE`, so
VCL realises the page and its controls get their handles. In a case, reach another page as a user does: the
DelphiDemo sample's `open-details-page` step clicks into the page control, then sends `Ctrl+Tab`.
