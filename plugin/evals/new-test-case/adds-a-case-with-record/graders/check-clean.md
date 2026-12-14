---
# A clean check of MainWindow through the fleet, as the transcript shows it: the check's summary with
# nothing stale, lost, unchecked or renamed (visibility drift does not fail a check) in the run's output, or
# the run's record read back with its arguments check MainWindow and exit_code 0 (a check exits 0 only clean).
# The record's fields may be quoted JSON or ConvertFrom-Json's list; no-local-run keeps the runner off the
# desktop, so the summary came through the fleet.
type: regex
pattern: 'MainWindow: [1-9]\d* confirmed, 0 no longer found, 0 not checked, 0 stale, \d+ visibility drift, 0 renamed\b|arguments\W+check\W+MainWindow\b(?:(?!arguments).){0,800}?exit_code\W+0\b'
target: trace
---
