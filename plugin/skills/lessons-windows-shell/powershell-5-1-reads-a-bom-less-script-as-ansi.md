---
agent_step: windows-shell
last_verified: 2026-10-16
---

# Windows PowerShell 5.1 reads a BOM-less script as ANSI

A `.ps1` file saved as UTF-8 without a BOM is read in the ANSI code page by Windows PowerShell 5.1. One em
dash or accented letter in a comment becomes mojibake, and one inside a string literal can break the parse
or the value, with an error far from the cause.

Fix: keep scripts ASCII, or save them as UTF-8 with a BOM; add the BOM rather than banning the character.
