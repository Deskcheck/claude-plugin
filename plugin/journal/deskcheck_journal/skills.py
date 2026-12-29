"""The skill map.

A skill map gives each skill a role (helper.ROLES); `skill-start` records it, and the report flags a review skill
that ran without a `review-start` after it. A project's map is the JSON file its `[journal] skill_map` names, relative
to the project root - {"pins": {plugin: version}, "skills": {skill: role}}. Without one - no key, an invalid one (a
wrong type or a path that leaves the project: journal_config falls back to the default) or a file that cannot be read -
the module's NEUTRAL map applies: Claude Code's own skills and deskcheck's, no pins. A project's map replaces it, it is
not merged. The pins are the plugin versions the map was checked against: at session start drift() compares them with
Claude Code's installed_plugins.json, and the timing hook warns the Agent once, naming the map's file - a plugin update
may have renamed a skill, which then records as `unmapped`. Both files are read through pathgate: a map behind a link
(also one inside the project) is no map. Never raises.
"""
import json
import os
import re

from . import pathgate  # stdlib only: every file read through the gate, the Claude Code folder, same() across spellings

UNMAPPED = "unmapped"
# The neutral map: Claude Code's own skills and the deskcheck plugin's. No plugin is pinned, so no other plugin's skill.
NEUTRAL = {
    "code-review": "review",
    "security-review": "review",
    "simplify": "other",
    "deskcheck:gate": "gui-gate",
    "deskcheck:new-test-case": "other",
    "deskcheck:journal": "journal",
    "deskcheck:autonomy-report": "report",
}
_MAPS = {}  # the map file's normcased path (None: the neutral map) -> the map, read once per process
MAP_LIMIT = 1 << 20  # a skill map is a few kilobytes


def map_file(root):
    """(the map's file as `[journal] skill_map` names it, its path) for the checkout `root`; (None, None) when it
    names none (unset or invalid) or `root` is unknown."""
    if not root:
        return None, None
    try:
        from . import helper
        rel = helper.settings(root)["skill_map"]
    except Exception:
        return None, None
    if not rel:
        return None, None
    return rel, os.path.join(str(root), *rel.replace("\\", "/").split("/"))


def load(root=None):
    """{"file": the map's file as configured or None, "pins": {plugin: version}, "skills": {skill: role}} for the
    checkout `root` - its own map, else the neutral one (no `root`, no valid `skill_map`, a file that cannot be read)."""
    rel, path = map_file(root)
    key = os.path.normcase(path) if path else None
    if key not in _MAPS:
        _MAPS[key] = _read(rel, path)
    return _MAPS[key]


def _read(rel, path):
    if path:
        try:
            data = json.loads(pathgate.read_text(path, MAP_LIMIT, errors="strict"))
            return {"file": rel, "pins": dict(data.get("pins") or {}), "skills": dict(data.get("skills") or {})}
        except (OSError, ValueError, AttributeError, TypeError):
            pass
    return {"file": None, "pins": {}, "skills": dict(NEUTRAL)}


# Claude Code names a skill of a folder below the repo root (a worktree's, a monorepo package's) `<folder path>:<skill>`:
# a path with a separator (a drive letter allowed), then the skill's own name, itself perhaps a plugin's
# `<plugin>:<skill>`. A plugin's prefix holds no separator, so it never matches; neither does a one-segment folder
# (`apps:deploy`, the same shape). A path that holds a `:` of its own matches, but the rest after that `:` is no
# skill's name, so it stays unmapped.
DIRECTORY_SCOPED = re.compile(r"^(?:[A-Za-z]:)?[^:]*[/\\][^:]*:(.+)$")


def lookup(roles, skill):
    """The role `roles` (a skill map's "skills") gives `skill`; a directory-scoped name falls back to its skill's
    own name, the role the map gives that name. Never raises: a name that is no text is unmapped."""
    if not isinstance(skill, str):
        return UNMAPPED
    if skill in roles:
        return roles[skill]
    scoped = DIRECTORY_SCOPED.match(skill)
    return roles.get(scoped.group(1), UNMAPPED) if scoped else UNMAPPED


def role_of(skill, root=None):
    return lookup(load(root)["skills"], skill)


def plugins_file():
    """Claude Code's record of installed plugins, in the user's Claude Code folder (pathgate.claude_config)."""
    return (os.environ.get("DESKCHECK_JOURNAL_PLUGINS_FILE")
            or os.path.join(pathgate.claude_config(), "plugins", "installed_plugins.json"))


def installed(root, path=None):
    """{plugin name: version} as Claude Code loads it for `root`: this project's entry, else the
    user-scope one."""
    from .stale import JSON_LIMIT
    try:
        plugins = json.loads(pathgate.read_text(path or plugins_file(), JSON_LIMIT, encoding="utf-8-sig",
                                                errors="strict")).get("plugins") or {}
    except (OSError, ValueError, AttributeError):
        return {}
    found = {}
    for key, entries in plugins.items():
        if not isinstance(entries, list):
            continue
        name = str(key).split("@", 1)[0]
        project = [e for e in entries if isinstance(e, dict) and e.get("scope") == "project"
                   and isinstance(e.get("projectPath"), str) and pathgate.same(e["projectPath"], root)]
        user = [e for e in entries if isinstance(e, dict) and e.get("scope") == "user"]
        chosen = (project or user or [None])[0]
        if chosen and chosen.get("version"):
            found[name] = str(chosen["version"])
    return found


def drift(root, path=None):
    """[(plugin, installed version, pinned version)] for every plugin the checkout's map pins whose installed
    version differs; a plugin not installed is no drift, and the neutral map pins none."""
    pins = load(root)["pins"]
    if not pins:
        return []
    have = installed(root, path)
    return [(name, have[name], pin) for name, pin in sorted(pins.items())
            if name in have and have[name] != pin]


def warning(root):
    """The session-start line, or None. It names the map's file as `[journal] skill_map` names it."""
    found = drift(root)
    if not found:
        return None
    return ("Telemetry: %s - a renamed skill now records as unmapped; check %s and update its "
            "pins." % ("; ".join("plugin %s is %s, the skill map pins %s" % d for d in found),
                       load(root)["file"]))
