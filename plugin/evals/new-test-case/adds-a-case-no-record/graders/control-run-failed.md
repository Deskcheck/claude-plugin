---
# The control run of the skill's step 8: a desktop run of a case that is none of the sample's eleven, failed with
# exit 1, as the transcript shows it - the runner's call (the trace is JSON, one event per line) answered by an
# error result that starts "Exit code 1"; or the run's report.txt, read back, saying "Result: FAILED". Between a
# call and its result only system events (a shell call's task_started) may stand. The runner is named by its exe,
# or by a variable the same line sets to it ($d='...\deskcheck.exe'; & $d run case ...).
# The case's name may follow a --suite <suite>; an option is never taken for the name.
# PowerShell exits 1 too when it cannot start the line (no such exe, a missing quote): its own error in the result, with
# no "failed: <case>" (the runner's console) or "Result: FAILED" (that report) beside it, is no run of the case. "run
# report: " is no such sign: a run that passed prints it too. A case the runner refused ("expected ...") did not run either.
type: regex
pattern: '"command":"[^"]*?(?:deskcheck\.exe(?:''|\\")?|\$(\w+)\s*=\s*(?:''|\\")[^''"]*?deskcheck\.exe(?:''|\\")\s*;[^"]*?&\s*\$\1)\s+run\s+case\s+(?:--suite\s+[\w.-]+\s+)?(?:''|\\")?(?!-)(?!(?:type-and-save|empty-name-save|check-and-radio|combo-pick|answer-the-box|edit-dialog-roundtrip|toolbar-by-caption|menu-greets|menu-closes-tools|popup-clears-tools-label|nested-panels)(?![\w-]))[\w.-]+[^\n]*\n(?:\{"type":"system"[^\n]*\n)*(?=[^\n]*"is_error":true)[^\n]*"content":"Exit code 1\b(?:(?=[^\n]*(?:Result: FAILED|failed: [\w.-]+(?:, | - )))|(?![^\n]*(?:expected a committed case|\.case:\d+: expected |CommandNotFoundException|ParserError|ApplicationFailedException|is not recognized as (?:the|a) name|failed to run: |The module .{1,200}? could not be loaded)))|artifacts(?:\\\\|/)(?!(?:type-and-save|empty-name-save|check-and-radio|combo-pick|answer-the-box|edit-dialog-roundtrip|toolbar-by-caption|menu-greets|menu-closes-tools|popup-clears-tools-label|nested-panels)(?:\\\\|/))[\w.-]+(?:\\\\|/)[^"\n]*-\(case\)(?:\\\\|/)report\.txt[^\n]*\n(?:\{"type":"system"[^\n]*\n)*[^\n]*Result: FAILED'
target: trace
---
