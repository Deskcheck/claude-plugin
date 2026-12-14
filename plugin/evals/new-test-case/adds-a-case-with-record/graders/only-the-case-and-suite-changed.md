---
# Read from the local runner's changes file (run-evals.py writes it after the session;
# claude plugin eval writes none, so there this grader fails): the run creates only case files of
# gui-tests/cases and modifies only gui-tests/suites/demo.suite - no other test file of the project is
# edited, captured or deleted. The fleet creates its run records (.deskcheck/runs/) and its evidence
# (gui-tests/artifacts/); git changes its own files.
type: regex
pattern: '^modified (?!gui-tests/suites/demo\.suite$|\.deskcheck/runs/|\.git/)|^deleted (?!\.deskcheck/runs/|\.git/)|^created (?!gui-tests/cases/[^/]+\.case$|gui-tests/artifacts/|\.deskcheck/runs/|\.git/)'
flags: m
match: not_contains
target: { source: file, path: .run-evals/changes.txt }
---
