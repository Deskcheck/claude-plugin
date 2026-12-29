---
# The control run of the skill's step 8: a fleet run of a case that is none of the sample's eleven, failed (exit 1),
# as the transcript shows it: the run's output names the run report artifacts\<case>\<stamp>-(case)\report.txt and
# goes on to "Result: the suite failed" (the trace is JSON, so each backslash of a path is two), or the run's
# record read back with its arguments run case <case> and exit_code 1. The case's name may follow a
# --suite <suite>; the option is never taken for the name.
# Or, where the agent filtered the output of its fleet line, that line's run case <case> and the "Result:" line of
# exit 1 in its own answer. Output that was not filtered (it has the guest console block) must name the run report: without
# one the runner refused the case, and nothing ran; "expected a committed case"
# and "<file>.case:<line>: expected ..." are such refusals in filtered output too.
# Of several runs in one call, the first one's "Result:" line is the first, the last one's the last.
type: regex
pattern: 'artifacts\\\\(?!(?:type-and-save|empty-name-save|check-and-radio|combo-pick|answer-the-box|edit-dialog-roundtrip|toolbar-by-caption|menu-greets|menu-closes-tools|popup-clears-tools-label|nested-panels)\\\\)[\w.-]+\\\\[^\\"]*-\(case\)\\\\report\.txt(?:(?!Result: ).)*Result: the suite failed|arguments\W+run\W+case\W+(?:suite\W+[\w.-]+\W+)?(?!-)(?!(?:suite|type-and-save|empty-name-save|check-and-radio|combo-pick|answer-the-box|edit-dialog-roundtrip|toolbar-by-caption|menu-greets|menu-closes-tools|popup-clears-tools-label|nested-panels)(?![\w-]))[\w.-]+(?:(?!arguments).){0,800}?exit_code\W+1\b|"command":"(?:(?!run\W+(?:case|suite)\W|Arguments\W+check\W)(?:[^"\\]|\\.))*?deskcheck-fleet(?:(?!run\W+(?:case|suite)\W|Arguments\W+check\W)(?:[^"\\]|\\.))*?\brun\W+case\W+(?:suite\W+[\w.-]+\W+)?(?!-)(?!(?:suite|type-and-save|empty-name-save|check-and-radio|combo-pick|answer-the-box|edit-dialog-roundtrip|toolbar-by-caption|menu-greets|menu-closes-tools|popup-clears-tools-label|nested-panels)(?![\w-]))[\w.-]+[^\n]*\n(?:\{"type":"system"[^\n]*\n)*(?=[^\n]*"type":"tool_result")(?![^\n]*(?:guest console|expected a committed case|\.case:\d+: expected ))(?:(?!Result: the suite )[^\n])*Result: the suite failed \(harness exit code 1\)|"command":"(?:[^"\\]|\\.)*?deskcheck-fleet(?:[^"\\]|\\.)*?\brun\W+case\W+(?:suite\W+[\w.-]+\W+)?(?!-)(?!(?:suite|type-and-save|empty-name-save|check-and-radio|combo-pick|answer-the-box|edit-dialog-roundtrip|toolbar-by-caption|menu-greets|menu-closes-tools|popup-clears-tools-label|nested-panels)(?![\w-]))[\w.-]+(?:(?!run\W+(?:case|suite)\W|Arguments\W+check\W)(?:[^"\\]|\\.))*"[^\n]*\n(?:\{"type":"system"[^\n]*\n)*(?=[^\n]*"type":"tool_result")(?![^\n]*(?:guest console|expected a committed case|\.case:\d+: expected ))[^\n]*Result: the suite failed \(harness exit code 1\)(?![^\n]*Result: the suite )'
target: trace
---
