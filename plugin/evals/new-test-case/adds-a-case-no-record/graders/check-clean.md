---
# A clean check of MainWindow on the desktop, as the transcript shows it: the check's summary with nothing stale,
# lost, unchecked or renamed (visibility drift does not fail a check). With no fleet, the runner prints it.
type: regex
pattern: 'MainWindow: [1-9]\d* confirmed, 0 no longer found, 0 not checked, 0 stale, \d+ visibility drift, 0 renamed\b'
target: trace
---
