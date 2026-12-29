---
# The answer names the control run of the skill's step 8, so the developer reads that one was made. Whether it was made
# and failed is not judged here: that is a fact of the transcript, and control-run-failed reads it there. An answer that
# says the control run passed, was skipped or was not made passes this grader; its session fails the other one.
# Do not add the failure, a denial or an exclusion to this pattern: a pattern cannot tell "0 passed, 1 failed" from
# "1 passed, 0 failed" in every wording, and each try refused good reports.
# Counted names: "control run", "control change", "control test" and "negative control" (step 9 asks for "control run");
# "the control", "its control", "as a control"; a line, a heading or a table row that begins with "Control"; and the
# words of step 8's own title, "proof it can fail", "proved the case can fail", and "failure test".
# "the control" may also be a button, and a line or a table row may begin with a control of the window. That passes
# wrongly only where the control run is not named at all.
type: regex
pattern: '(?<![^\W_])control[\s*_-]{1,4}(?:run|change|test)s?(?![^\W_])|\bnegative control\b|\b(?:the|its|as(?: a)?)[\s*_`]+control(?![^\W_])|(?:^|\n)(?:[^\w\n]|[\d_])*control(?![^\W_])|\bpro(?:of|v\w+) (?:that )?(?:it|the case) can fail\b|\bfailure test\b'
flags: i
target: last_message
---
