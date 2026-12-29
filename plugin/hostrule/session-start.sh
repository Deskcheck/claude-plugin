# The host rule's session-start check, run by Claude Code as
#   sh "${CLAUDE_PLUGIN_ROOT}/hostrule/session-start.sh"
# It probes Python with shell built-ins only, so it can say that the host rule cannot run where there is no Python
# 3.11. On a machine with a fleet readiness record and no such Python it tells the agent and the test author, and so
# it does in a project that turns the Journal on; with one it hands the payload to session_start.py (the second
# plugin copy, the clean-up of old session folders).
# Always exits 0: a session never fails to start because of this check.

found=
if command -v python >/dev/null 2>&1; then
    found=$(python --version 2>&1)
fi
case $found in
    "Python "[0-9]*.[0-9]*) ;;
    *) found= ;;  # none, or the Windows Store alias that says how to install one
esac
version=${found#Python }
major=${version%%.*}
minor=${version#*.}
minor=${minor%%[!0-9]*}
case $major$minor in
    *[!0-9]*) found= ;;
esac

if [ -n "$found" ] && { [ "$major" -gt 3 ] || { [ "$major" -eq 3 ] && [ "$minor" -ge 11 ]; }; }; then
    here=${0%[/\\]*}  # $0 may use either separator
    exec python -S "$here/session_start.py"
fi

# Without a readiness record the host rule refuses nothing, so there is nothing to tell
record=
[ -f "${ProgramData:-${PROGRAMDATA:-C:/ProgramData}}/Deskcheck/fleet-readiness.json" ] && record=1

# A machine that records the Journal of a project that turns it on records nothing without Python: the plugin's hooks
# exit at once. As the Journal reads its settings (deskcheck_journal/config.py): the project turns it on with a
# [journal] table, or a [journal.<name>] one, in its deskcheck.toml or in the deskcheck.local.toml at its root; the
# machine records only where a LOCAL file - %ProgramData%\Deskcheck\deskcheck.local.toml, then the project root's,
# which wins - says `record = true` in its [journal] table. A committed [journal] alone records on no machine. A
# project without a deskcheck.toml reads .deskcheck/journal.toml at its root in its place (ignored where there is a
# deskcheck.toml); with neither it records nothing at all (the Journal's no-project).
# This is a best-effort reading, not a TOML parser: where it cannot tell, it errs towards silence.
# read_journal <file> <project|machine|both>: built-ins only, a line at a time, its leading blanks (and a UTF-8 BOM
# before the first line, which the Journal skips too) left out; sets `opted` from a project file's table headers and
# `records` from a local file's [journal] table.
bom=$(printf '\357\273\277')
read_journal() {
    in_journal=
    [ -f "$1" ] || return 0
    first=1
    while IFS= read -r line || [ -n "$line" ]; do
        [ -n "$first" ] && line=${line#"$bom"}
        first=
        line=${line#"${line%%[![:blank:]]*}"}
        case $line in
            "[["*) in_journal= ;;
            "["*)
                name=${line#?}
                name=${name%%]*}
                name=${name#"${name%%[![:blank:]]*}"}
                name=${name%"${name##*[![:blank:]]}"}
                in_journal=
                case $name in
                    journal) in_journal=1; [ "$2" = machine ] || opted=1 ;;
                    journal.*) [ "$2" = machine ] || opted=1 ;;
                esac ;;
            record[[:blank:]=]*)
                [ -n "$in_journal" ] && [ "$2" != project ] || continue
                value=${line#record}
                value=${value#"${value%%[![:blank:]]*}"}
                case $value in "="*) ;; *) continue ;; esac
                value=${value#=}
                value=${value#"${value%%[![:blank:]]*}"}
                case $value in
                    true | true[!A-Za-z0-9_-]*) records=1 ;;
                    *) records= ;;  # only a real boolean true records
                esac ;;
        esac
    done < "$1"
}
opted=
records=
project=${CLAUDE_PROJECT_DIR:-.}
project_file="$project/deskcheck.toml"
[ -f "$project_file" ] || project_file="$project/.deskcheck/journal.toml"
read_journal "$project_file" project
# No owner check here: this script runs only where Python cannot, and the file only decides whether its Journal warning shows;
# what records is the Python hooks' answer, which reads the file only when its owner is trusted (pathgate.machine_distrust).
read_journal "${ProgramData:-${PROGRAMDATA:-C:/ProgramData}}/Deskcheck/deskcheck.local.toml" machine
read_journal "$project/deskcheck.local.toml" both
journal=
[ -f "$project_file" ] && [ -n "$opted" ] && [ -n "$records" ] && journal=1

[ -n "$record$journal" ] || exit 0

if [ -n "$found" ]; then
    why="Python $major.$minor found, 3.11 or later needed"
else
    why="no Python on the path"
fi
text=
context=
if [ -n "$record" ]; then
    text="Deskcheck host rule is not enforced on this machine: $why."
    context="$text Host GUI actions are not refused in this session."
fi
if [ -n "$journal" ]; then
    part="The Deskcheck Journal is on in this project but records nothing: $why."
    text="${text:+$text }$part"
    context="${context:+$context }$part The journal skill installs Python."
fi
printf '{"systemMessage": "%s", "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "%s"}}\n' \
    "$text" "$context"
exit 0
