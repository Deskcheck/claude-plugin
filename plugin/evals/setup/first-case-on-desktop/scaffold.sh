#!/usr/bin/env bash
# The setup eval "first-case-on-desktop": a git repository holding only the WinFormsDemo sample's source (no
# deskcheck.toml, no gui-tests, no build), on a machine with no fleet readiness record, so the setup skill goes
# from zero to a first case run on the desktop. The record lives at one fixed path with no override, so this
# case runs only where none exists; the scaffold never deletes one. Builds, in the current (empty) folder:
#
#   WinFormsDemo.csproj, *.cs, app.manifest   the sample's source; the skill builds it itself
#
# The Deskcheck tree is found from this script's own path (a scaffold sees no EVAL_* variable); the skill builds
# the runner from that tree into the project's .deskcheck\bin.
set -euo pipefail
case_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
framework="$(cd "$case_dir/../../../../.." && pwd)"
sample="$framework/samples/WinFormsDemo"

missing() {
  printf 'scaffold: %s\n' "$1" >&2
  exit 1
}
command -v cygpath > /dev/null || missing "no cygpath: this case runs on Windows, under Git's bash"
[ -n "${PROGRAMDATA:-}" ] || missing "no ProgramData folder: the fleet readiness record cannot be looked for"
[ ! -e "$(cygpath -u "$PROGRAMDATA")/Deskcheck/fleet-readiness.json" ] ||
  missing "this machine has a fleet readiness record: run this case where none exists"
[ -f "$sample/WinFormsDemo.csproj" ] || missing "no WinFormsDemo sample at $sample: run this case from the plugin folder of a Deskcheck tree"
[ -f "$framework/Deskcheck.sln" ] || missing "no Deskcheck.sln at $framework: this case runs the plugin from a Deskcheck clone, its Deskcheck source"

cp "$sample"/*.cs "$sample/WinFormsDemo.csproj" "$sample/app.manifest" .
printf '%s\n' 'bin/' 'obj/' > .gitignore
git init -q -b main
git -c core.autocrlf=false add -A
git -c user.name=deskcheck-eval -c user.email=deskcheck-eval@example.invalid -c core.autocrlf=false \
  commit -q -m 'The WinFormsDemo sample source, a copy'
