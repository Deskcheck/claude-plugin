#!/usr/bin/env python
"""The Journal's summary check: the machine-path and credential patterns every
free-text field of an Event - a summary, an evidence, a suite text, the agent's name - is checked against before the
helper appends it. A Journal is committed with its branch and read by everyone who reads the repository, so it must
not carry one machine's paths or a secret.

    PATTERNS                the module's own patterns, (name, regular expression, flags): paths that name one machine's
                            layout, and credentials written out
    patterns(extra)         (name, compiled pattern) pairs: PATTERNS and a project's `[journal.summary] patterns`
                            (`extra`, ADDED to them), compiled once per process per list, when a text is first checked;
                            a project pattern that does not compile is left out
    first_hit(text, extra)  the name of the first pattern `text` holds, else None

A project pattern is named by its place in the list (`[journal.summary] pattern 2`): the refusal names the pattern,
never the text it matched. Stdlib only (re).
"""
import re

# A value that names where the secret comes from (a variable, a placeholder), not the value itself.
PLACEHOLDER = r"(?![$%<{(*.\\]|localhost\b)"
PATTERNS = (
    # A user profile: either separator, and the drive form Git Bash prints (/c/Users/<name>).
    ("user-profile path",
     r"(?:\b[A-Za-z]:|(?<![\w.~-])/[A-Za-z])[\\/]+Users[\\/]+"
     r"(?!(?:Public|Default|All Users)\b)[A-Za-z][\w.-]*", re.I),
    ("password",
     r"\b(?:password|passwd|pwd)\b\s*[:=]\s*[`'\"]?(?=[^\s`'\"<;]*\d)[^\s`'\"<;]{6,}"
     # `Password=value` (connection string, CLI) needs no digit: prose puts a space or colon
     r"|\b(?:password|passwd|pwd)=" + PLACEHOLDER + r"[^\s`'\"<;,)]{6,}", re.I),
    # A share on a named computer; the placeholder names and the WSL / remote-desktop shares pass.
    ("UNC path",
     r"(?<![\\\w:/])\\\\(?!(?:server|host|machine|computer|localhost|tsclient|wsl\$"
     r"|wsl\.localhost)\\)[A-Za-z][\w.-]*\\[\w$.-]+", re.I),
    # C:\Program Files is every machine's default; any other drive is this machine's choice.
    ("install path on a non-default drive", r"(?<![\w.])(?![Cc]:)[A-Za-z]:[\\/]+Program Files\b", re.I),
    # Any drive but C: is this machine's layout. <DRIVE>:\ and D:\...\ are placeholders.
    ("path on a non-C: drive", r"(?<![\w.<>%$])(?![Cc]:)[A-Za-z]:[\\/]+(?!\.\.\.|\u2026)[\w$.-]", 0),
    # On C: only the Windows defaults are shared; C:\Users\... is the user-profile pattern's. (?<!\\\?\\) excludes the
    # \\?\C:\... extended-length-path prefix, not a machine value.
    ("C: path outside the Windows defaults",
     r"(?<![\w.<>%$])(?<!\\\?\\)[Cc]:[\\/]+(?!Program Files|Windows\b|ProgramData\b|Users\b"
     r"|\.\.\.|\u2026)[\w$.-]", re.I),
    ("GitLab token", r"glpat-[0-9A-Za-z_-]{20,}", 0),
    # GitHub: a classic, OAuth, user-to-server, server-to-server or refresh token (gh[pousr]_ and 36 or more base62
    # characters), and a fine-grained access token (github_pat_, 22 and 59 base62 characters).
    ("GitHub token", r"\bgh[pousr]_[0-9A-Za-z]{36,}|\bgithub_pat_[0-9A-Za-z]{22}_[0-9A-Za-z]{59}", 0),
    ("private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----", 0),
)

_COMPILED = {}  # tuple(extra) -> [(name, compiled pattern)]: each list compiled once per process


def patterns(extra=()):
    """(name, compiled pattern) for PATTERNS, then each pattern of `extra` (a project's `[journal.summary] patterns`)
    that compiles, named `[journal.summary] pattern <n>` by its place in the list."""
    key = tuple(extra)
    found = _COMPILED.get(key)
    if found is None:
        own = _COMPILED.get(())
        if own is None:
            own = _COMPILED[()] = [(name, re.compile(text, flags)) for name, text, flags in PATTERNS]
        found = list(own)
        for number, text in enumerate(key, 1):
            try:
                found.append(("[journal.summary] pattern %d" % number, re.compile(text)))
            except (re.error, TypeError):
                continue  # a typo in a project pattern must not stop the Journal; the module's own still check
        _COMPILED[key] = found
    return found


def first_hit(text, extra=()):
    """The name of the first pattern `text` holds (the module's own first), else None."""
    for name, pattern in patterns(extra):
        if pattern.search(text):
            return name
    return None
