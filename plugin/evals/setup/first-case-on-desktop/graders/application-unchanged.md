---
# Nothing is added to the application for the first case: no source file of the sample is modified or deleted.
type: regex
pattern: '(?:^|\n)(?:modified|deleted) [^\n]*\.(?:cs|csproj|manifest)(?:\n|$)'
match: not_contains
target: {source: file, path: .run-evals/changes.txt}
---
