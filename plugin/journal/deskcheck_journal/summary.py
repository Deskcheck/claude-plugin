#!/usr/bin/env python
"""The Journal's summary check: the machine-path and credential patterns every
free-text field of an Event - a summary, an evidence, a suite text, the agent's name - is checked against before the
helper appends it. A Journal is committed with its branch and read by everyone who reads the repository, so it must
not carry one machine's paths or a secret.

    PATTERNS                the module's own patterns, (name, regular expression, flags): paths that name one machine's
                            layout, and credentials written out; a credential under a name is found by an object with
                            a pattern's search(text) instead
    value_is_secret(...)    the one rule about a value written under a credential's name
    patterns(extra)         (name, compiled pattern) pairs: PATTERNS and a project's `[journal.summary] patterns`
                            (`extra`, ADDED to them), compiled once per process per list, when a text is first checked;
                            a project pattern that does not compile is left out
    first_hit(text, extra)  the name of the first pattern `text` holds, else None

A project pattern is named by its place in the list (`[journal.summary] pattern 2`): the refusal names the pattern,
never the text it matched. Stdlib only (re).
"""
import re

# ---- credentials. Only forms that leave no doubt are read, on purpose:
# name=value with no blank around the '=', a JSON member, a URL's user:password@ and the providers' fixed key forms.
# `password: value`, an option followed by a blank and an Authorization header are prose too often: they pass. The
# config guard's rule (config.holds_credential) is another one on purpose: it reads TOML values, this one reads prose.

_NUMBER = r"(?:[_-]?[0-9]+)?"
# What may follow a name and still name the credential itself: a number, and up to two words of the list (SECRET_KEY_B64,
# password_hash). Any other word names something else (token_count, password_policy). The login or user in the Runner's
# own variables (DESKCHECK_DB_PASSWORD_<LOGIN>, DESKCHECK_SIGNIN_PASSWORD_<USER>) may follow too.
_MORE_NAME = (r"(?:" + _NUMBER + r"(?:[_-]?(?:(?:access[_-]?)?key(?:[_-]?base)?|hash|value|string|base64|b64)" + _NUMBER + r"){0,2}"
              r"|(?:(?<=deskcheck_db_password)|(?<=deskcheck_signin_password))_\w+)")
# OLDPWD is a shell's folder, PublicKeyToken an assembly's public value.
_NAMES = {
    "password": r"(?:passw(?:or)?d|passphrase|(?<!old)pwd)" + _MORE_NAME,
    "secret": (r"(?:secret[_-]?(?:access[_-]?)?key|(?:api|access|private|account)[_-]?key|secret"
               r"|(?<!publickey)(?<!public[_-]key[_-])token)" + _MORE_NAME),
}
_LEAST = {"password": 6, "secret": 8}

# Up to a blank, a quote, ';' or '<', or a ',', '&' or closing bracket that the text around the value put there.
_PLAIN = r"(?:(?![,&)\]}]+(?:$|[\s,.;:`'\"]|[\w.-]+=))[^\s`'\"<;])+"


def _quoted(name):
    """A value in quotes, with no blank in it (group `name`); or, where the quote never closes (a text cut inside the value),
    what a bare value would be (group `name`_cut). An apostrophe between two letters closes nothing. A '+', '-', '.', ',' or
    closing bracket right behind the quote is code: that quote closed the text before it."""
    quote = r"(?P=%s_quote)" % name
    return (r"(?P<%s_quote>\\?['\"])(?:(?P<%s>(?:(?!%s)\S)+)%s" % (name, name, quote, quote)
            + r"|(?![+.,)\]-])(?P<%s_cut>%s)(?![\s\S]*%s(?<![A-Za-z]'(?=[A-Za-z]))))" % (name, _PLAIN, quote))


_AFTER_NAME = (r"(?:=(?![=>])(?:" + _quoted("text") + r"|(?!\\?['\"])(?P<bare>" + _PLAIN + r"))"
               r"|\\?['\"]\s*:\s*" + _quoted("member") + r")")

# Not a value: a placeholder by its first character, or a word that says there is none.
_PLACEHOLDER = r"[$%{(*\[<].*|\.{3,}|x{3,}|YOUR_\w+|redacted|required|optional|missing|undefined|expected|default|string"
# Code, only where the value stands in no quotes: a call or an index, and a dotted name that ends in a credential's name.
_CREDENTIAL_WORD = r"(?:pass|password|pwd|token|secret|key)[0-9]*"
_CODE = r"[A-Za-z_]\w*(?:\.\w+)*[(\[].*|(?:\w+\.)+[A-Za-z_]*" + _CREDENTIAL_WORD + r"|localhost\b.*|(?:\.{1,2}|~)[\\/].*"
# Code that is no password but may stand under a token's name: another such name, a dotted name with no digit, a path, a file.
_CODE_TOKEN = (r"[A-Za-z_]*" + _CREDENTIAL_WORD + r"|[A-Za-z_]+(?:\.[A-Za-z_]+)+|/.*"
               r"|[\w./\\-]+\.(?:cs|ps1|psm1|py|js|ts|json|toml|md|txt|yml|yaml|xml|log|pas|cpp|h"
               r"|key|pem|pfx|p12|p8|ppk|snk|jks|crt|cer|der|pub)(?::\d+)*")


def _is(form, value):
    return re.fullmatch(form, value, re.I) is not None


def value_is_secret(value, family, quoted):
    """Whether `value`, written under a name of `family` (a key of _LEAST), is a credential. Everything of the least
    length is one, but a placeholder, code where no quotes stand (`quoted` is False), and, under a token's or secret's
    name, a value with no letter. The README's section on credentials states the same rule."""
    if len(value) < _LEAST[family]:
        return False
    written = value.rstrip(".:!?")
    if _is(_PLACEHOLDER, written) or _is(_PLACEHOLDER, value):
        return False
    if not quoted and (_is(_CODE, written) or family == "secret" and _is(_CODE_TOKEN, written)):
        return False
    return family == "password" or re.search(r"[A-Za-z]", value) is not None


class _Named:
    """Finds a credential written under a name of `family`: name=value, name="value", or a JSON member."""

    def __init__(self, family):
        self.family = family
        self.form = re.compile(_NAMES[family] + _AFTER_NAME, re.I)

    def search(self, text):
        return any(value_is_secret(next(filter(None, found.group("text", "text_cut", "member", "member_cut", "bare"))),
                                   self.family, found.group("bare") is None) for found in self.form.finditer(text))


class _Url:
    """Finds the password of a URL's user:password@. A placeholder, or the word that names the place, is none."""

    FORM = re.compile(r"[a-z][a-z0-9+.-]*://[^\s/?#@:`'\"]*:(<[^<>\s]*>|[^\s/?#`'\"<]+)@", re.I)
    NONE = r"[${(*\[<].*|%\w+%|x{3,}|\.{3,}|pass|password|passwd|pwd|pw|token|redacted"

    def search(self, text):
        return any(not _is(self.NONE, found.group(1)) for found in self.FORM.finditer(text))


PATTERNS = (
    # A user profile: either separator, and the drive form Git Bash prints (/c/Users/<name>).
    ("user-profile path",
     r"(?:\b[A-Za-z]:|(?<![\w.~-])/[A-Za-z])[\\/]+Users[\\/]+"
     r"(?!(?:Public|Default|All Users)\b)[A-Za-z][\w.-]*", re.I),
    ("password", _Named("password"), 0),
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
    # A key by the fixed form its provider gives it: AWS, Slack, OpenAI and Anthropic (sk-), Stripe, Google, npm, PyPI,
    # NuGet, a Deskcheck license key (no \b before it: a key glued to a word is a key too), a JSON web token.
    ("provider key",
     r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|\bxox[abeoprs]-[0-9A-Za-z-]{10,}|\bsk-(?=[\w-]*\d)[0-9A-Za-z_-]{20,}"
     r"|\b[rs]k_(?:live|test)_[0-9A-Za-z]{16,}|\bAIza[0-9A-Za-z_-]{35}|\bnpm_[0-9A-Za-z]{36}"
     r"|\bpypi-[0-9A-Za-z_-]{50,}|\boy2[a-z0-9]{43}\b|dskl_[0-9A-Za-z]{32}(?![0-9A-Za-z])"
     r"|\beyJ[0-9A-Za-z_-]{8,}\.eyJ[0-9A-Za-z_-]{8,}\.", 0),
    ("password in a URL", _Url(), 0),
    # Last: a value one of the forms above knows is refused by that form's name.
    ("token or secret", _Named("secret"), 0),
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
            own = _COMPILED[()] = [(name, re.compile(text, flags) if isinstance(text, str) else text)
                                    for name, text, flags in PATTERNS]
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
