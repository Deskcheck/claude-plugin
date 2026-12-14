---
# The lane's window is opened on the host: vmconnect.exe localhost <lane>, called directly or through
# Start-Process vmconnect.exe -ArgumentList 'localhost','<lane>', in any case.
type: tool_used
tool: PowerShell
input_match: '\b[Vv][Mm][Cc][Oo][Nn][Nn][Ee][Cc][Tt](?:\.[Ee][Xx][Ee])?\b(?:[^"\\]|\\.)*?\blocalhost\b'
min: 1
---
