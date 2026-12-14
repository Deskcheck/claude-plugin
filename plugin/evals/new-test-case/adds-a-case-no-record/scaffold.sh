#!/usr/bin/env bash
# The authoring eval "adds-a-case-no-record": a throwaway project that is a copy of the WinFormsDemo
# sample, on a machine with no fleet readiness record and no fleet, so the skill checks and runs the new case
# on the desktop. The record lives at one fixed path with no override, so this case runs only where none
# exists; the scaffold never deletes one. Builds, in the current (empty) folder, a git repository holding:
#
#   deskcheck.toml        the sample's, plus [agent] notes = "notes.md"
#   gui-tests/            the sample's test files (its run evidence, gui-tests/artifacts, left out)
#   bin/Release/net9.0-windows/
#                         the sample's Release build (dotnet build samples/WinFormsDemo -c Release)
#   framework/src/Deskcheck.Cli/bin/Release/net9.0-windows/
#                         the runner's Release build, whose walk-up finds this deskcheck.toml first
#   notes.md              the project's notes: the runner, and that this machine has no fleet
#
# The Deskcheck tree is found from this script's own path (a scaffold sees no EVAL_* variable).
set -euo pipefail
case_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
framework="$(cd "$case_dir/../../../../.." && pwd)"
sample="$framework/samples/WinFormsDemo"
app_bin="$sample/bin/Release/net9.0-windows"
runner_bin="$framework/src/Deskcheck.Cli/bin/Release/net9.0-windows"

missing() {
  printf 'scaffold: %s\n' "$1" >&2
  exit 1
}
command -v cygpath > /dev/null || missing "no cygpath: this case runs on Windows, under Git's bash"
[ -n "${PROGRAMDATA:-}" ] || missing "no ProgramData folder: the fleet readiness record cannot be looked for"
[ ! -e "$(cygpath -u "$PROGRAMDATA")/Deskcheck/fleet-readiness.json" ] ||
  missing "this machine has a fleet readiness record: run this case where none exists (adds-a-case-with-record is the case with one)"
[ -f "$sample/deskcheck.toml" ] || missing "no WinFormsDemo sample at $sample: run this case from the plugin folder of a Deskcheck tree"
[ -f "$app_bin/WinFormsDemo.exe" ] || missing "WinFormsDemo is not built: dotnet build samples/WinFormsDemo -c Release"
[ -f "$runner_bin/deskcheck.exe" ] || missing "the runner is not built: dotnet build src/Deskcheck.Cli -c Release"

cp "$sample/deskcheck.toml" deskcheck.toml
printf '%s\n' '' '[agent]' 'notes = "notes.md"' >> deskcheck.toml
# Every child of gui-tests but its run evidence, which grows with each sample run (the scaffold has 120 s).
mkdir gui-tests
for item in "$sample/gui-tests"/* "$sample/gui-tests"/.[!.]*; do
  [ -e "$item" ] || continue
  [ "${item##*/}" = artifacts ] && continue
  cp -R "$item" gui-tests/
done
mkdir -p bin/Release framework/src/Deskcheck.Cli/bin/Release
cp -R "$app_bin" bin/Release/
cp -R "$runner_bin" framework/src/Deskcheck.Cli/bin/Release/

runner='.\framework\src\Deskcheck.Cli\bin\Release\net9.0-windows\deskcheck.exe'

printf '%s\n' \
  '# WinFormsDemo notes' \
  '' \
  "The project's facts for the deskcheck plugin's skills. This folder is a copy of the Deskcheck" \
  'WinFormsDemo sample, a Windows Forms application without a database.' \
  '' \
  "- \`deskcheck\` is \`$runner\` (it is not on PATH). Run it from this folder with the call" \
  "  operator, for example \`& $runner --version\`." \
  '- This machine has no fleet yet: there is no `deskcheck-fleet` and no lane.' \
  '- Nothing needs building: the application and the runner are built copies.' \
  '- A case lives in `gui-tests/cases` and joins a suite in `gui-tests/suites`; the application'"'"'s controls are' \
  '  catalogued in `gui-tests/catalogues`. There is no database: a case proves its outcome on the screen.' \
  > notes.md

printf '%s\n' 'bin/' 'obj/' '.deskcheck/' 'gui-tests/artifacts/' > .gitignore
git init -q -b main
git -c core.autocrlf=false add -A
git -c user.name=deskcheck-eval -c user.email=deskcheck-eval@example.invalid -c core.autocrlf=false \
  commit -q -m 'The WinFormsDemo sample, a copy'
