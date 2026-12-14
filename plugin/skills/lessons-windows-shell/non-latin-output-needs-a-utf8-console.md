---
agent_step: windows-shell
last_verified: 2026-10-18
---

# Non-Latin text from a redirected Windows PowerShell shows as question marks

A Windows PowerShell 5.1 whose output is redirected (a CI log, a pipe to another program, a captured tool
call) renders text in the code page the process started with, so Cyrillic, Greek or Chinese text arrives as
`?`. Setting `[Console]::OutputEncoding` in the middle of the run did not reach the redirected `Write-Host`
output (measured 2026-10-18). The reverse also bites: a program that switches the console to code page 65001
leaves it there for every later command in that console, so a test that expects the default code page fails
after it.

Fix: start PowerShell under UTF-8 when you need to read such text, for example
`cmd /c "chcp 65001 >nul & powershell -File <script>"`, and set the code page a test depends on (`chcp 437`
or `chcp 65001`) instead of inheriting it.
