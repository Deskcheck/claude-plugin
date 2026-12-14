---
agent_step: adding-an-application
last_verified: 2026-10-16
---

# A WPF tab control whose template lacks `PART_SelectedContentHost` shows no page content to UIA

In WPF the selected page's content is a child of its `TabItem` in the automation tree, and the standard
template exposes it through `PART_SelectedContentHost`. A custom tab control (a ribbon, a hideable tab strip)
whose template has no such part exposes no page content to UIA at all: UIA `FromPoint` over the page returns
only the tab control. No UIA setting brings it back.

Look for this in the first capture of a WPF window with tabs or a ribbon. If the cases need that content,
the application needs the in-app WPF adapter, which reads the application's automation peers in-process and
fills that gap; for an application you do not own, that is a patch that adds the adapter to its test build.
