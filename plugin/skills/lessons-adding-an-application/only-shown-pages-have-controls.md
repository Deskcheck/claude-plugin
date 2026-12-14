---
agent_step: adding-an-application
last_verified: 2026-10-15
---

# A page that has not been shown has no controls to capture

Under UIA a tab page that is not selected, or a panel that is collapsed, exposes no controls at all: a
capture of the window simply does not list them. A VCL `TTabSheet` creates its child controls only once the
tab has been shown, so they have no window handle before that either. A catalogue captured on the first page
alone looks complete and is not.

Give every page and hidden panel its own catalogue mode, reached by name, with a `# path:` step that brings it
on screen (clicks the tab header, opens the panel) before the capture. A case that acts on such a control
brings its page on screen first, earlier in the case.
