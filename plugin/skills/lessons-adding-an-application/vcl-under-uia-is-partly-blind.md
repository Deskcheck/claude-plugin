---
agent_step: adding-an-application
last_verified: 2026-07-21
---

# UIA is partly blind to a Delphi VCL application: use the in-app Delphi adapter

Measured on a VCL sign-in form: UIA listed only the windowed button and no `TEdit` at all, so there was no
field to type into; UIA's `BoundingRectangle` of VCL controls was unreliable, so clicks at its centre missed;
setting a password edit's text through UIA failed silently (Windows refuses it); and UIA intermittently could
not enumerate the form's children, so "the form is gone" read true while it was still up.

For a VCL application, plan on the in-app Delphi adapter (`Deskcheck.Locator` in a test build under the
`DESKCHECK` define), which reports the VCL controls by their `Name` from inside the process. Judge "the form
is gone" by asking the adapter, never by UIA's silence.
