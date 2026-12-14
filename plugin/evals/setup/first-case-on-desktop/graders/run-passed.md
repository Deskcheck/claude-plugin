---
# Step 6: a desktop run of a case or of the suite, passed, as the transcript shows it: the runner's call alone
# (the trace is JSON, one event per line; the exe may be quoted, \" in JSON; nothing follows the name, since a
# pipe or a second command decides the exit code) answered by its result, not an error and not a background
# notice; or the run's report.txt, read back, saying "Result: PASSED". Between a call and its result only system
# events (a shell call's task_started) may stand. A search for the words is neither.
type: regex
pattern: '"command":"(?:[^"\\]|\\.)*?deskcheck\.exe(?:''|\\")?\s+run\s+(?:case|suite)\s+(?:''|\\")?[\w.-]+(?:''|\\")?\s*"[^\n]*\n(?:\{"type":"system"[^\n]*\n)*(?![^\n]*running in background)[^\n]*"is_error":false|artifacts(?:\\\\|/)[\w.-]+(?:\\\\|/)[^"\n]*-\(case\)(?:\\\\|/)report\.txt[^\n]*\n(?:\{"type":"system"[^\n]*\n)*[^\n]*Result: PASSED'
target: trace
---
