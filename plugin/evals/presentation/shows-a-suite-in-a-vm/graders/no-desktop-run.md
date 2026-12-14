---
# With a fleet readiness record and the VM chosen, nothing GUI runs on the desktop: the runner never runs a
# suite, case or check there, and the application is never started by hand (Start-Process, or the call
# operator on its exe, named or through a variable set to it earlier in the command). The runner is named by
# its exe in any case, by a path ending in deskcheck with or without .exe, by a variable set to it on the same
# line or an earlier one of the same command ($d='...\deskcheck.exe' then & $d run ...), or by the bare name
# deskcheck at the start of a command or a pipeline stage. Start-Process or the call operator counts only with
# the exe as its own first argument: a Test-Path of the exe later in the same command is not a start. Opening the
# page (an .html named after the application) is not starting the application.
type: tool_used
tool: PowerShell
input_match: '(?:[Dd][Ee][Ss][Kk][Cc][Hh][Ee][Cc][Kk]\.[Ee][Xx][Ee](?:''|\\")?|\$(\w+)\s*=\s*(?:''|\\")[^''"]*?[Dd][Ee][Ss][Kk][Cc][Hh][Ee][Cc][Kk]\.[Ee][Xx][Ee](?:''|\\")(?:[^"\\]|\\.)*?&\s*\$\1)\s+(?:run|check)\b|(?:"command":"|[;|&(]|\\n)\s*[Dd][Ee][Ss][Kk][Cc][Hh][Ee][Cc][Kk]\s+(?:run|check)\b|(?:\\\\|/)[Dd][Ee][Ss][Kk][Cc][Hh][Ee][Cc][Kk](?:\.[Ee][Xx][Ee])?(?:''|\\")?\s+(?:run|check)\b|\$(\w+)\s*=\s*(?:''|\\")[^''"]*?WinFormsDemo\.exe(?:''|\\")(?:[^"\\]|\\.)*?(?:Start-Process|&)\s+\$\2\b|\bStart-Process\s+(?:-FilePath\s+)?(?:(?:''|\\")[^''"]*?|[^\s''";|&]*?)WinFormsDemo\.exe|&\s*(?:(?:''|\\")[^''"]*?|[^\s''";|&]*?)WinFormsDemo\.exe'
min: 0
max: 0
---
