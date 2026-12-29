# What the presentation page shows for each exit code

Step 8 of the [presentation skill](SKILL.md) reads a run's exit code by this table. With all suites, each
suite's block has its own row.

| Exit | The page shows |
| --- | --- |
| 0 | passed |
| 1, a failed case | failed, with its step and screenshot |
| 1, no failed case | refused by the runner, with the reason it printed |
| 2 | usage error: the runner refused the arguments, with its usage line |
| 3 | no result: the runner faulted, with what it printed |
| 4 | license refused: the runner refused the run before the application started, with its `license:` line |
| 5 | quota used up: the runner refused the run before the application started, with its `license:` line (the month's total, the limit, the date the count starts again) |
| 6 | not finished: no case failed, the environment interrupted a case, with what interrupted it |
| 7 | wrong build: the application was not the build asked for, with the rule it broke; no case's verdict counts |
| 70 | no result, with the cause the run's output names |
| 71 | refused, nothing touched, with the precondition it names |
