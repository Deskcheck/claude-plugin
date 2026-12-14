---
agent_step: adding-an-application
last_verified: 2026-10-16
---

# Under UIA a WPF window without a root `x:Name` has no id

UIA gives a WPF window the root element's `x:Name` as its AutomationId. A window without one has an empty id
and the UIA class name `Window`, like every other WPF window, so only its title tells it apart; in one
application that was the options window and about thirty dialogs. A case cannot name such a window, and the
catalogue has nothing to key it on.

With the UIA adapter, give each such window an alias by its exact title in `deskcheck.toml`
(`[windows]`, for example `Options = { title = "My Application - Options" }`); a title that changes with the
document or the language cannot be aliased. The in-app WPF adapter needs no alias: it names such a window by
its class.
