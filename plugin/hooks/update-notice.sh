# What a Claude Code session start says of a Deskcheck update, run by Claude Code as
#   sh "${CLAUDE_PLUGIN_ROOT}/hooks/update-notice.sh"
# It holds no update logic: it finds the newest installed release's runner and hands over to `update notice`, which
# prints the hook's answer (or nothing), starts a way back that was not made, and at most once a day starts a license
# check in the background. A release without that command prints its usage text to stdout and ends with 2.
# Only an installed release's runner is started, never the project's .deskcheck/bin: that folder can come with a
# repository somebody else wrote.
# Shell built-ins only besides the runner. Always exits 0: a session never fails to start because of this check.

project=${CLAUDE_PROJECT_DIR:-.}
[ -f "$project/deskcheck.toml" ] || exit 0
[ -n "${LOCALAPPDATA-}" ] || exit 0

exe=
newest=-1
for runner in "$LOCALAPPDATA"/Deskcheck/releases/*/runner/deskcheck.exe; do
    [ -f "$runner" ] || continue
    version=${runner%/runner/deskcheck.exe}
    version=${version##*[/\\]}
    major=${version%%.*}
    rest=${version#*.}
    minor=${rest%%.*}
    patch=${rest#*.}
    # Three numbers of at most five digits; a download that was cut (.dl-*) or a release moved aside is no release.
    case $major$minor$patch in *[!0-9]*) continue ;; esac
    [ "$major.$minor.$patch" = "$version" ] || continue
    [ -n "$major" ] && [ -n "$minor" ] && [ -n "$patch" ] || continue
    [ ${#major} -le 5 ] && [ ${#minor} -le 5 ] && [ ${#patch} -le 5 ] || continue
    # A leading zero would read as octal, and no release has one.
    case $major in 0?*) continue ;; esac
    case $minor in 0?*) continue ;; esac
    case $patch in 0?*) continue ;; esac
    number=$(( (major * 100000 + minor) * 100000 + patch ))
    if [ "$number" -gt "$newest" ]; then
        newest=$number
        exe=$runner
    fi
done
[ -n "$exe" ] || exit 0

answer=$("$exe" update notice --project "$project" 2>/dev/null </dev/null) || exit 0
case $answer in
    '{"systemMessage":'*) printf '%s\n' "$answer" ;;
esac
exit 0
