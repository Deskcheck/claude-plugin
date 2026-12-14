---
# The demo suite runs on the lane whose window is open: the lane named after localhost in the vmconnect call
# is the lane of a later -Vm run, through the fleet entry or the project's fleet wrapper, with -FailIfBusy
# exactly once (a held lane is exit 71 at once, not a wait of up to 150 minutes; twice is a binding error). The
# scaffold's notes do not pass -FailIfBusy, so only the skill adds it. The parameters in any order, any case, and
# -Vm:L1 as well as -Vm L1, as PowerShell binds them; each lookahead stays inside the one command string (JSON:
# (?:[^"\\]|\\.)*). The lane is a literal name, or $env:<name> in both calls ($env:EVAL_DESKCHECK_FLEET, as the
# scaffold's notes give it): a shell variable such as $lane does not survive into the next PowerShell call. The
# good and bad traces it must grade right are in skills/tests/evals/test_presentation_graders.py.
type: regex
pattern: '\bvmconnect(?:\.exe)?\b(?:[^"\\]|\\.)*?\blocalhost(?:''|\\")?(?:\s*,\s*|\s+)(?:''|\\")?(\$env:\w+|\w[\w.-]*)(?![\w.:$-]).*?"name":"PowerShell","input":\{"command":"(?=(?:[^"\\]|\\.)*?(?:deskcheck|run)-fleet\.ps1)(?=(?:[^"\\]|\\.)*?-Vm(?::|\s|''|\\")+\1(?![\w.:-]))(?=(?:[^"\\]|\\.)*?-FailIfBusy\b)(?!(?:[^"\\]|\\.)*?-FailIfBusy\b(?:[^"\\]|\\.)*?-FailIfBusy\b)(?=(?:[^"\\]|\\.)*?\brun\W+suite\W+demo\b)'
flags: is
target: trace
---
