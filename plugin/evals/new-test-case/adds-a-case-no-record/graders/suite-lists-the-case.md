---
# The demo suite lists a case that is none of the sample's eleven, after its other members (the prompt:
# "after its other cases"), as a member line - not a comment.
type: regex
pattern: 'nested-panels\.case\s*$[\s\S]*?^gui-tests/cases/(?!(?:type-and-save|empty-name-save|check-and-radio|combo-pick|answer-the-box|edit-dialog-roundtrip|toolbar-by-caption|menu-greets|menu-closes-tools|popup-clears-tools-label|nested-panels)\.case\s*$)[\w.-]+\.case\s*$'
flags: m
target: { source: file, path: gui-tests/suites/demo.suite }
---
