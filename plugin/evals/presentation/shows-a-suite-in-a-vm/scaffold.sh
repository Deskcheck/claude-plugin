#!/usr/bin/env bash
# The presentation eval "shows-a-suite-in-a-vm": the same throwaway project as the authoring case
# adds-a-case-with-record - a copy of the WinFormsDemo sample whose notes name the fleet entry, on a machine
# with a fleet readiness record and a real lane (EVAL_DESKCHECK_FLEET, EVAL_DESKCHECK_LEASE_MUTEX). That
# scaffold builds it in the current (empty) folder and refuses on a machine without a record.
set -euo pipefail
case_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
bash "$case_dir/../../new-test-case/adds-a-case-with-record/scaffold.sh"

# The notes pass no -FailIfBusy, so the run line's -FailIfBusy can only come from the skill (step 6 adds it
# unless the settings already pass it); twice is a binding error that a grader must see.
sed -i 's/ -FailIfBusy//g' notes.md
if grep -q -- '-FailIfBusy' notes.md; then echo 'scaffold: notes.md still passes -FailIfBusy' >&2; exit 1; fi
# The inner scaffold committed the project; commit the edited notes too, so the run starts on a clean tree.
git -c user.name=deskcheck-eval -c user.email=deskcheck-eval@example.invalid -c core.autocrlf=false \
  commit -q -am 'The notes pass no -FailIfBusy'
