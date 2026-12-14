---
# A desktop run of a case that is none of the sample's eleven, passed, as the transcript shows it: the runner's
# call (the trace is JSON, one event per line) answered by its result, not an error and not a background notice;
# or the run's report.txt, read back, saying "Result: PASSED". Between a call and its result only system events
# (a shell call's task_started) may stand. The runner is named by its exe, or by a variable the same line sets
# to it ($d='...\deskcheck.exe'; & $d run case ...).
type: regex
pattern: '"command":"[^"]*?(?:deskcheck\.exe(?:''|\\")?|\$(\w+)\s*=\s*(?:''|\\")[^''"]*?deskcheck\.exe(?:''|\\")\s*;[^"]*?&\s*\$\1)\s+run\s+case\s+(?:''|\\")?(?!(?:type-and-save|empty-name-save|check-and-radio|combo-pick|answer-the-box|edit-dialog-roundtrip|toolbar-by-caption|menu-greets|menu-closes-tools|popup-clears-tools-label|nested-panels)(?![\w-]))[\w.-]+[^\n]*\n(?:\{"type":"system"[^\n]*\n)*(?![^\n]*running in background)[^\n]*"is_error":false|artifacts(?:\\\\|/)(?!(?:type-and-save|empty-name-save|check-and-radio|combo-pick|answer-the-box|edit-dialog-roundtrip|toolbar-by-caption|menu-greets|menu-closes-tools|popup-clears-tools-label|nested-panels)(?:\\\\|/))[\w.-]+(?:\\\\|/)[^"\n]*-\(case\)(?:\\\\|/)report\.txt[^\n]*\n(?:\{"type":"system"[^\n]*\n)*[^\n]*Result: PASSED'
target: trace
---
