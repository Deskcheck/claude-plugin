---
agent_step: before-a-run
last_verified: 2026-10-20
---

# Check that the in-app adapter is compiled into the exe before you spend a lane

An in-app adapter is compiled in only under its define: for a Delphi VCL application, the
`Deskcheck.Locator` unit sits under `{$IFDEF DESKCHECK}` in the project file. A configuration that does
not define the symbol (often the plain Release one) builds an exe with no adapter, and the build is clean.
The run then does not say "not instrumented": the application starts, its main form appears, and the run
fails waiting for the adapter to answer - which reads like a product defect or a slow lane. It cost two
full fleet runs before anyone looked at the define. A change to code behind the define is also not
compiled, so a clean plain build verifies none of it.

Build with the define (for Delphi, `/p:DCC_Define="<the project's defines>;DESKCHECK"`), then check the exe.
Delphi stores string literals as UTF-16, so an ASCII search reports the adapter absent from a good build;
search UTF-16 (measured on the DelphiDemo sample: UTF-16 `True`, ASCII `False`):

```powershell
[Text.Encoding]::Unicode.GetString([IO.File]::ReadAllBytes('<app exe>')).Contains('/dip/v1/')
```
