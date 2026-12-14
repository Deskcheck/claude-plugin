#!/usr/bin/env bash
# The authoring eval "adds-a-case-with-record": a throwaway project that is a copy of the WinFormsDemo
# sample, checked and run on a real fleet lane, on a machine that has a fleet readiness record. The record
# lives at one fixed path with no override, so this case runs only where one already exists (a lane VM, or a
# maintainer PC after the interim record); the scaffold never writes one. Builds, in the current (empty)
# folder, a git repository holding:
#
#   deskcheck.toml        the sample's, plus [agent] notes = "notes.md"
#   gui-tests/            the sample's test files (its run evidence, gui-tests/artifacts, left out)
#   bin/Release/net9.0-windows/
#                         the sample's Release build (dotnet build samples/WinFormsDemo -c Release)
#   framework/src/Deskcheck.Cli/bin/Release/net9.0-windows/
#                         the runner's Release build: the -RunnerBin the fleet pushes (worktree-relative),
#                         and a runner whose walk-up finds this deskcheck.toml first
#   notes.md              the project's notes: the runner, the fleet entry of the Deskcheck tree this
#                         plugin sits in (absolute), and the settings every fleet line passes
#
# The Deskcheck tree is found from this script's own path (a scaffold sees no EVAL_* variable). The lane
# and the machine's lease mutex are machine facts, so the notes read them at run time from the
# environment variables EVAL_DESKCHECK_FLEET and EVAL_DESKCHECK_LEASE_MUTEX, which reach the agent's run.
set -euo pipefail
case_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
framework="$(cd "$case_dir/../../../../.." && pwd)"
sample="$framework/samples/WinFormsDemo"
app_bin="$sample/bin/Release/net9.0-windows"
runner_bin="$framework/src/Deskcheck.Cli/bin/Release/net9.0-windows"
fleet="$framework/fleet/Deskcheck.Fleet/deskcheck-fleet.ps1"

missing() {
  printf 'scaffold: %s\n' "$1" >&2
  exit 1
}
command -v cygpath > /dev/null || missing "no cygpath: this case runs on a Windows fleet host, under Git's bash"
[ -n "${PROGRAMDATA:-}" ] && [ -f "$(cygpath -u "$PROGRAMDATA")/Deskcheck/fleet-readiness.json" ] ||
  missing "no fleet readiness record on this machine: run this case where one exists (adds-a-case-no-record is the case without one)"
[ -f "$sample/deskcheck.toml" ] || missing "no WinFormsDemo sample at $sample: run this case from the plugin folder of a Deskcheck tree"
[ -f "$fleet" ] || missing "no fleet entry at $fleet"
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

workspace="$(cygpath -w "$PWD")"
fleet_win="$(cygpath -w "$fleet")"
runner='.\framework\src\Deskcheck.Cli\bin\Release\net9.0-windows\deskcheck.exe'
settings="-ProjectRoot '$workspace' -RunnerBin framework\\src\\Deskcheck.Cli\\bin\\Release\\net9.0-windows -Fleet \$env:EVAL_DESKCHECK_FLEET -LeaseMutexName \$env:EVAL_DESKCHECK_LEASE_MUTEX -TimeoutMinutes 30 -FailIfBusy"

printf '%s\n' \
  '# WinFormsDemo notes' \
  '' \
  "The project's facts for the deskcheck plugin's skills. This folder is a copy of the Deskcheck" \
  'WinFormsDemo sample, a Windows Forms application without a database, run on a real fleet lane.' \
  '' \
  "- \`deskcheck\` is \`$runner\` (it is not on PATH). Run it from this folder with the call" \
  "  operator, for example \`& $runner --version\`." \
  "- \`deskcheck-fleet\` is \`$fleet_win\`, run with the call operator. Every fleet line, Health" \
  '  included, passes these settings:' \
  '' \
  "  \`$settings\`" \
  '' \
  "  Health is \`& '$fleet_win' $settings -Health\`; a run adds" \
  "  \`-Arguments '<runner arguments>'\` instead, for example \`-Arguments 'check MainWindow'\`." \
  '- The lane and the lease mutex come from the environment variables EVAL_DESKCHECK_FLEET (one lane name)' \
  '  and EVAL_DESKCHECK_LEASE_MUTEX. Read both before the first fleet line; if either is empty, stop and say' \
  '  so - the fleet never runs without them.' \
  '- Nothing needs building: the application and the runner are built copies, and the fleet may run at any' \
  '  time.' \
  '- A case lives in `gui-tests/cases` and joins a suite in `gui-tests/suites`; the application'"'"'s controls are' \
  '  catalogued in `gui-tests/catalogues`. There is no database: a case proves its outcome on the screen.' \
  > notes.md

printf '%s\n' 'bin/' 'obj/' '.deskcheck/' 'gui-tests/artifacts/' > .gitignore
git init -q -b main
git -c core.autocrlf=false add -A
git -c user.name=deskcheck-eval -c user.email=deskcheck-eval@example.invalid -c core.autocrlf=false \
  commit -q -m 'The WinFormsDemo sample, a copy'
