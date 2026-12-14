---
# The control run of the skill's step 8: a fleet run of a case that is none of the sample's eleven, failed (exit 1),
# as the transcript shows it: the run's output names the run report artifacts\<case>\<stamp>-(case)\report.txt and
# goes on to "Result: the suite failed" (the trace is JSON, so each backslash of a path is two), or the run's
# record read back with its arguments run case <case> and exit_code 1. The case's name may follow a
# --suite <suite>; the option is never taken for the name.
type: regex
pattern: 'artifacts\\\\(?!(?:type-and-save|empty-name-save|check-and-radio|combo-pick|answer-the-box|edit-dialog-roundtrip|toolbar-by-caption|menu-greets|menu-closes-tools|popup-clears-tools-label|nested-panels)\\\\)[\w.-]+\\\\[^\\"]*-\(case\)\\\\report\.txt(?:(?!Result: ).)*Result: the suite failed|arguments\W+run\W+case\W+(?:suite\W+[\w.-]+\W+)?(?!-)(?!(?:suite|type-and-save|empty-name-save|check-and-radio|combo-pick|answer-the-box|edit-dialog-roundtrip|toolbar-by-caption|menu-greets|menu-closes-tools|popup-clears-tools-label|nested-panels)(?![\w-]))[\w.-]+(?:(?!arguments).){0,800}?exit_code\W+1\b'
target: trace
---
