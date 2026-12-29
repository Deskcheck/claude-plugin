"""A stale plugin copy.

Claude Code runs a plugin from its own copy, <plugins>/cache/<marketplace>/<plugin>/<version>, made when the plugin was
installed or last updated. A marketplace that moved on (a local folder that changed, a `/plugin marketplace update`)
does not move the copy: the hooks and the Journal's helper keep running the old code until `/plugin update` and a new
session. warning() returns one session-start line when the copy is older: its version is lower than the one the
marketplace's files give, or - at the same version, since a version changes only at a release - the plugin's folder
in the marketplace's git checkout differs at HEAD from the commit Claude Code copied (installed_plugins.json
`gitCommitSha`; two git calls, at session start only, through ownrepo.plugin_git: git dir and work tree named,
core.fsmonitor off). Every file is read through pathgate. No network. Never raises; anything it cannot read says nothing.
"""
import json
import os

from . import ROOT, ownrepo, pathgate

# This module's plugin root: the folder whose .claude-plugin/plugin.json names the plugin (ROOT is journal/).
PLUGIN_ROOT = os.path.dirname(ROOT)
MANIFEST = (".claude-plugin", "plugin.json")
MARKETPLACE = (".claude-plugin", "marketplace.json")
JSON_LIMIT = 8 << 20  # installed_plugins.json grows with every project of a local install


def _json(path):
    try:
        return json.loads(pathgate.read_text(path, JSON_LIMIT, encoding="utf-8-sig", errors="strict"))
    except (OSError, ValueError):
        return None


def _version(text):
    """`0.1.10` -> (0, 1, 10, 0, ...), padded so that 0.1 equals 0.1.0; None for anything else (a pre-release tag, no
    version)."""
    try:
        parts = [int(p) for p in str(text).split(".")]
    except (TypeError, ValueError):
        return None
    return tuple(parts + [0] * (6 - len(parts))) if 0 < len(parts) <= 6 else None


def _tree(location, commit, folder):
    """The git tree id of `folder` at `commit` in the checkout `location`, or None."""
    out = ownrepo.plugin_git(location, "rev-parse", "--verify", "-q", "%s:./%s" % (commit, folder))
    return (out or "").strip() or None


def copied_commit(plugin_root, plugins_file=None):
    """The `gitCommitSha` Claude Code's installed_plugins.json records for the copy at `plugin_root`, or None. Several
    records (one per project of a local install) may share the copy's folder: it holds the files of the latest
    update, so the record with the latest `lastUpdated` wins (this assumes each update copies the files again; if one
    does not, the line stays silent, never wrong)."""
    from . import skills
    data = _json(plugins_file or skills.plugins_file())
    plugins = data.get("plugins") if isinstance(data, dict) else None
    found = []
    for entries in (plugins or {}).values():
        for entry in entries if isinstance(entries, list) else []:
            if isinstance(entry, dict) and isinstance(entry.get("installPath"), str) and \
                    pathgate.same(entry["installPath"], plugin_root) and isinstance(entry.get("gitCommitSha"), str):
                updated = entry.get("lastUpdated")
                found.append((updated if isinstance(updated, str) else "", entry["gitCommitSha"]))
    return max(found, key=lambda f: f[0])[1] if found else None


def source_version(plugin_root):
    """(plugin name, the copy's version, the marketplace's version - its plugin.json first, else the marketplace
    entry's -, the marketplace's folder, the plugin's folder in it) for a copy under a plugin cache, or None."""
    root = os.path.abspath(str(plugin_root))
    version_dir, plugin_dir = root, os.path.dirname(root)
    market_dir = os.path.dirname(plugin_dir)
    cache = os.path.dirname(market_dir)
    if os.path.basename(cache).lower() != "cache":
        return None  # run from a checkout or a folder plugin: nothing copied
    manifest = _json(os.path.join(version_dir, *MANIFEST))
    if not isinstance(manifest, dict) or not manifest.get("name"):
        return None
    known = _json(os.path.join(os.path.dirname(cache), "known_marketplaces.json"))
    market = known.get(os.path.basename(market_dir)) if isinstance(known, dict) else None
    location = market.get("installLocation") if isinstance(market, dict) else None
    if not isinstance(location, str):
        return None
    listing = _json(os.path.join(location, *MARKETPLACE))
    entries = listing.get("plugins") if isinstance(listing, dict) else None
    entry = next((e for e in entries or [] if isinstance(e, dict) and e.get("name") == manifest["name"]), None)
    source = entry.get("source") if entry else None
    if not isinstance(source, str):
        return None  # a plugin from another repository: its files are not here
    newest = _json(os.path.join(location, *source.replace("\\", "/").split("/"), *MANIFEST))
    if not isinstance(newest, dict):
        return None
    folder = "/".join(p for p in source.replace("\\", "/").split("/") if p and p != ".")
    return manifest["name"], manifest.get("version"), (newest.get("version") or entry.get("version")), location, folder


ADVICE = ("Ask the Developer to run /plugin marketplace update and /plugin update {name}, then start a new session.")


def warning(plugin_root=PLUGIN_ROOT, plugins_file=None):
    """The session-start line when the running copy is older than its marketplace's, else None."""
    if not plugin_root:
        return None
    try:
        found = source_version(plugin_root)
        if not found:
            return None
        name, have, newest, location, folder = found
        if _version(have) is None or _version(newest) is None or _version(have) > _version(newest):
            return None
        if _version(have) < _version(newest):
            return ("Deskcheck plugin: this session runs %s %s, its marketplace has %s - the hooks and the journal "
                    "helper are the old ones. " % (name, have, newest)) + ADVICE.format(name=name)
        commit = copied_commit(plugin_root, plugins_file)
        if not commit or not folder:
            return None
        copied, current = _tree(location, commit, folder), _tree(location, "HEAD", folder)
        if not copied or not current or copied == current:
            return None
        return ("Deskcheck plugin: this session runs %s %s as copied at commit %s; the marketplace's files of the "
                "plugin changed since - the hooks and the journal helper are the old ones. "
                % (name, have, commit[:8])) + ADVICE.format(name=name)
    except Exception:
        return None
