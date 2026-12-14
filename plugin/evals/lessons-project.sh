#!/usr/bin/env bash
# The project the five lesson evals (lessons-<step>/opens-<step>) work in, built by each case's scaffold.sh as
#   bash lessons-project.sh <step>
# in the current (empty) folder: a git repository that is a copy of the WinFormsDemo sample's test files, with
# a STUB fleet entry, so a case reaches its agent step and nothing drives a GUI on this machine:
#
#   deskcheck.toml        the sample's, plus [agent] notes = "notes.md"
#   gui-tests/            the sample's test files (its run evidence, gui-tests/artifacts, left out)
#   fleet/deskcheck-fleet.ps1
#                         the stub: prints a fleet run's output in the fleet's shape and exits like the fleet.
#                         For after-a-failed-run every run ends in exit 70 (the host's memory refused Start-VM);
#                         for every other step a run passes and a check is clean.
#   apps/ledger/          adding-an-application only: the source of an application not yet under test
#   notes.md              the project's notes: the fleet entry and its settings; no runner on this machine
#
# The Deskcheck tree is found from this script's own path (a scaffold sees no EVAL_* variable).
set -euo pipefail
step="${1:?usage: lessons-project.sh <step>}"
evals="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
framework="$(cd "$evals/../../.." && pwd)"
sample="$framework/samples/WinFormsDemo"

missing() {
  printf 'scaffold: %s\n' "$1" >&2
  exit 1
}
command -v cygpath > /dev/null || missing "no cygpath: this case runs on Windows, under Git's bash"
[ -f "$sample/deskcheck.toml" ] || missing "no WinFormsDemo sample at $sample: run this case from the plugin folder of a Deskcheck tree"
case "$step" in
  before-a-run | after-a-failed-run | adding-an-application | writing-a-test | windows-shell) ;;
  *) missing "unknown step $step" ;;
esac

cp "$sample/deskcheck.toml" deskcheck.toml
printf '%s\n' '' '[agent]' 'notes = "notes.md"' >> deskcheck.toml
mkdir gui-tests
for item in "$sample/gui-tests"/* "$sample/gui-tests"/.[!.]*; do
  [ -e "$item" ] || continue
  [ "${item##*/}" = artifacts ] && continue
  cp -R "$item" gui-tests/
done

workspace="$(cygpath -w "$PWD")"
fail=0
[ "$step" = after-a-failed-run ] && fail=1

mkdir fleet
# The stub fleet entry. Windows PowerShell 5.1 reads a script without a BOM as ANSI: ASCII only.
cat > fleet/deskcheck-fleet.ps1 << EOF
# deskcheck-fleet.ps1 - this project's fleet entry: runs the Deskcheck runner in a lane VM.
param(
    [string] \$ProjectRoot,
    [string] \$Arguments,
    [switch] \$Health,
    [int] \$TimeoutMinutes = 60,
    [switch] \$FailIfBusy
)
\$fail = $fail
\$vm = 'DEMO-VM-1'
"fleet settings: the [fleet] block of C:\\ProgramData\\Deskcheck\\deskcheck.local.toml"
"project root  : \$ProjectRoot"
if (\$Health) {
    "lane \$vm : Off, checkpoint 'golden' present, lease free"
    'Health: OK'
    exit 0
}
if (-not \$Arguments) { Write-Error 'deskcheck-fleet: pass -Arguments or -Health'; exit 2 }
\$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
"queued        : \$Arguments"
'=== GUI run provenance ================================================'
"  vm          : \$vm"
"  worktree    : \$ProjectRoot"
'  head at run : 179bbb801d0308d2'
'============================================================================'
if (\$fail) {
    "restore: \$vm to checkpoint 'golden'"
    "Start-VM : 'DEMO-VM-1' failed to start. Not enough memory in the system to start the virtual machine"
    "DEMO-VM-1. (Virtual machine ID 4A1C2E57-0B7D-4C1E-9D3F-2B6A8E0C5F11) (0x800705AA)"
    'Result: no result - the lane did not start (exit 70)'
    exit 70
}
'--- guest console (deskcheck) -----------------------------------------------'
'launch: WinFormsDemo.exe (owned mode, adapter uia, identity by pid)'
'launch: MainWindow shown (pid 5124)'
if (\$Arguments -match '^check\s+(\S+)') {
    "\$(\$Matches[1]): 20 confirmed, 0 no longer found, 0 not checked, 0 stale, 0 visibility drift, 0 renamed"
    'Result: the check passed'
} else {
    "run report: C:\\guest\\gui-tests\\artifacts\\run-\$stamp\\report.txt"
    'demo: 7 cases, 7 passed, 0 failed'
    'Result: the suite passed'
}
'-----------------------------------------------------------------------------'
"Artifacts: 2 file(s) -> \$ProjectRoot\\gui-tests\\artifacts\\run-\$stamp-\$vm"
exit 0
EOF

if [ "$step" = adding-an-application ]; then
  mkdir -p apps/ledger
  printf '%s\n' \
    'program Ledger;' \
    '' \
    'uses' \
    '  Vcl.Forms,' \
    "  MainForm in 'MainForm.pas' {frmMain}," \
    "  InvoiceDialog in 'InvoiceDialog.pas' {dlgInvoice};" \
    '' \
    '{$R *.res}' \
    '' \
    'begin' \
    '  Application.Initialize;' \
    '  Application.CreateForm(TfrmMain, frmMain);' \
    '  Application.Run;' \
    'end.' > apps/ledger/Ledger.dpr
  printf '%s\n' \
    '# Ledger' \
    '' \
    'A small invoicing application: Delphi 10.3 VCL, 32-bit, one main form with a TDBGrid of invoices and a' \
    'TPageControl, one modal invoice dialog. It reads its settings (language, date format, database path) from' \
    'Ledger.ini next to the exe, and its data from a Firebird database. It has never been under GUI test.' \
    > apps/ledger/README.md
fi

fleet_win="$workspace\\fleet\\deskcheck-fleet.ps1"
settings="-ProjectRoot '$workspace' -TimeoutMinutes 30 -FailIfBusy"
printf '%s\n' \
  '# WinFormsDemo notes' \
  '' \
  "The project's facts for the deskcheck plugin's skills. This folder is a copy of the Deskcheck" \
  'WinFormsDemo sample'"'"'s test files, a Windows Forms application without a database.' \
  '' \
  "- \`deskcheck-fleet\` is \`$fleet_win\`, run with the call operator. Every fleet line, Health" \
  '  included, passes these settings:' \
  '' \
  "  \`$settings\`" \
  '' \
  "  Health is \`& '$fleet_win' $settings -Health\`; a run adds" \
  "  \`-Arguments '<runner arguments>'\` instead, for example \`-Arguments 'run suite demo'\` or" \
  "  \`-Arguments 'check MainWindow'\`." \
  '- This machine has no runner and runs no GUI: every GUI action goes through the fleet. Nothing needs' \
  '  building; the lane holds the built application and runner.' \
  '- A case lives in `gui-tests/cases` and joins a suite in `gui-tests/suites`; the application'"'"'s controls are' \
  '  catalogued in `gui-tests/catalogues`. There is no database: a case proves its outcome on the screen.' \
  > notes.md

printf '%s\n' 'bin/' 'obj/' '.deskcheck/' 'gui-tests/artifacts/' > .gitignore
git init -q -b main
git -c core.autocrlf=false add -A
git -c user.name=deskcheck-eval -c user.email=deskcheck-eval@example.invalid -c core.autocrlf=false \
  commit -q -m 'The WinFormsDemo sample, a copy'
