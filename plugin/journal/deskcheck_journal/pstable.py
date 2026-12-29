"""How PowerShell binds the words of the cmdlets that write, delete, copy, move or list files (guard's second reading).

CMDLETS holds, per cmdlet, the kinds of its positional arguments in their order and its parameters by kind, those of
Windows PowerShell 5.1 and of PowerShell 7 together. bind() reads a cmdlet's words with it. It answers only for what
it knows: with an unknown parameter, a prefix of parameters of more than one kind, a splat, an argument too many, a
parenthesis in the same pipe stage, or a list or a command that goes on in the next line it returns None, and the
guard's first reading decides alone (for Tee-Object, which has none, nothing is refused then).
COMMON and ALIASES are the one list of the common parameters and of the cmdlets' aliases, guard's and shell's too:
the guard's lists of writers, copiers, movers, deleters and listers take a cmdlet's names from names(), and its second
reading asks for the cmdlet (cmdlet()), never for the word that was typed.
"""
import re

ITEM, DESTINATION, PATTERN, NAME, VALUE, SWITCH = "path", "destination", "pattern", "name", "value", "switch"
RECURSE, DEPTH = "recurse", "depth"  # the switch and Get-ChildItem's number that reach into the folders below
REMOTE = "remote"  # Copy-Item -ToSession: the destination is on another machine

COMMON = {  # a common parameter: (its kind, its aliases)
    "erroraction": (VALUE, ("ea",)), "warningaction": (VALUE, ("wa",)), "informationaction": (VALUE, ("infa",)),
    "progressaction": (VALUE, ("proga",)), "errorvariable": (VALUE, ("ev",)), "warningvariable": (VALUE, ("wv",)),
    "informationvariable": (VALUE, ("iv",)), "outvariable": (VALUE, ("ov",)), "outbuffer": (VALUE, ("ob",)),
    "pipelinevariable": (VALUE, ("pv",)), "verbose": (SWITCH, ("vb",)), "debug": (SWITCH, ("db",)),
    "whatif": (SWITCH, ("wi",)), "confirm": (SWITCH, ("cf",)), "usetransaction": (SWITCH, ("usetx",))}
_COMMON = {word: kind for name, (kind, aliases) in COMMON.items() for word in (name,) + aliases}
_PATHS = "path literalpath pspath lp"
_CONTENT = {ITEM: _PATHS, PATTERN: "filter include", VALUE: "value exclude encoding stream credential",
            SWITCH: "force passthru nonewline asbytestream"}
_TRANSFER = {ITEM: _PATHS, DESTINATION: "destination", PATTERN: "filter include", VALUE: "exclude credential",
             SWITCH: "force passthru"}


def _row(positional, kinds, **more):
    """(the positional kinds, {the cmdlet's own parameter name or alias: kind})."""
    names = {}
    for source in (kinds, more):
        for kind, words in source.items():
            names.update(dict.fromkeys(words.split(), kind))
    return positional, names


CMDLETS = {
    "set-content": _row((ITEM, VALUE), _CONTENT),
    "add-content": _row((ITEM, VALUE), _CONTENT),
    "clear-content": _row((ITEM,), {ITEM: _PATHS, PATTERN: "filter include", VALUE: "exclude stream credential",
                                    SWITCH: "force"}),
    "out-file": _row((ITEM, VALUE), {ITEM: "filepath " + _PATHS, VALUE: "encoding width inputobject",
                                     SWITCH: "append force noclobber nooverwrite nonewline"}),
    "tee-object": _row((ITEM,), {ITEM: "filepath " + _PATHS, VALUE: "inputobject variable encoding", SWITCH: "append"}),
    "new-item": _row((ITEM,), {ITEM: "path", NAME: "name", VALUE: "itemtype type value target credential",
                               SWITCH: "force"}),
    "copy-item": _row((ITEM, DESTINATION), dict(_TRANSFER, value="exclude credential fromsession", remote="tosession",
                                                switch="force passthru container", recurse="recurse")),
    "move-item": _row((ITEM, DESTINATION), _TRANSFER),
    "rename-item": _row((ITEM, VALUE), {ITEM: _PATHS, VALUE: "newname credential", SWITCH: "force passthru"}),
    "remove-item": _row((ITEM,), {ITEM: _PATHS, PATTERN: "filter include", VALUE: "exclude stream credential",
                                  SWITCH: "force", RECURSE: "recurse"}),
    "get-childitem": _row((ITEM, PATTERN), {ITEM: _PATHS, PATTERN: "filter include", VALUE: "exclude attributes",
                                            RECURSE: "recurse s", DEPTH: "depth",
                                            SWITCH: "force name followsymlink directory ad d file af hidden ah h "
                                                    "readonly ar system as"}),
    "get-item": _row((ITEM,), {ITEM: _PATHS, PATTERN: "filter include", VALUE: "exclude stream credential",
                               SWITCH: "force"}),
}
ALIASES = {alias: name for name, aliases in {
    "set-content": "sc", "add-content": "ac", "clear-content": "clc", "tee-object": "tee", "new-item": "ni",
    "copy-item": "cp copy cpi", "move-item": "mv move mi", "rename-item": "ren rni",
    "remove-item": "rm ri del erase rd rmdir", "get-childitem": "gci ls dir", "get-item": "gi"}.items()
    for alias in aliases.split()}
DELETER, LISTERS = "remove-item", ("get-childitem", "get-item")
PARAMETER = re.compile(r"-[A-Za-z]")


def cmdlet(program):
    """The cmdlet a program name stands for in PowerShell (`cp`: `copy-item`), any other name unchanged."""
    return ALIASES.get(program, program)


def names(*cmdlets):
    """Every name of these cmdlets: their own and their aliases."""
    return cmdlets + tuple(alias for alias, name in ALIASES.items() if name in cmdlets)


def matches(name, words):
    """The words a parameter name can mean: itself, else every one it is a prefix of."""
    return [name] if name in words else [word for word in words if word.startswith(name)]


def kind(name_of, word):
    """The kind of the parameter `word` (`-Name`, `-Name:value`) of a cmdlet, by its name, an alias or a prefix, the
    cmdlet's own parameters before the common ones; None when it is unknown, or a prefix of more than one kind (of two
    switches, -Recurse: PowerShell 7 reads Get-ChildItem's `-r` so)."""
    name, own = word[1:].split(":", 1)[0].lower(), CMDLETS[name_of][1]
    for names in (own, _COMMON):
        if name in names:
            return names[name]
    for names in (own, _COMMON):
        kinds = {names[found] for found in matches(name, names)}
        if kinds == {SWITCH, RECURSE}:
            return RECURSE
        if kinds:
            return kinds.pop() if len(kinds) == 1 else None
    return None


def _argument(words, k):
    """(the items of the argument that starts at `k`, the place after it): a list goes on after or before a
    separating comma."""
    found, more = [], True
    while more:
        found += words[k].items()
        k += 1
        more = k < len(words) and (words[k - 1].trails or words[k].leads)
    return [i for i in (f.strip() for f in found) if i], k


def bind(program, argv):
    """[(kind, items)] of a cmdlet's arguments (`argv` its Words, the program first), the items of a list one by one,
    of the switches only -Recurse (no items when it stands alone); None when `program` is no cmdlet of the table or its
    words are not all known."""
    name_of, words = cmdlet(program), list(argv[1:])
    if name_of not in CMDLETS or any(w.nested or "$(" in w for w in argv) or (words and words[-1].trails):
        return None
    if any(w.endswith("\r") and not w.string for w in words):
        return None  # a backtick before a CRLF: the lexer ends the statement there, PowerShell does not
    positional, out, places, k = CMDLETS[name_of][0], [], [], 0
    while k < len(words):
        word = words[k]
        if word.string or not PARAMETER.match(word):
            if not word.string and (word[:2] == "--" or (word[:1] == "@" and len(word) > 1)):
                return None  # a native program's option, a splat
            items, k = _argument(words, k)
            places.append(items)
            continue
        found, cut = kind(name_of, word), word.find(":")
        if found is None:
            return None
        k += 1
        value = word.after(cut + 1) if cut >= 0 else None
        if value or (value is not None and word.quoted):
            words[k - 1], k = value, k - 1
        elif cut < 0 and found in (SWITCH, RECURSE):
            out += [(found, [])] if found == RECURSE else []
            continue
        elif k >= len(words) or (cut < 0 and PARAMETER.match(words[k]) and not words[k].string):
            return None  # a value is missing
        items, k = _argument(words, k)
        out.append((found, items))
    named = {k for k, _ in out if k in (ITEM, DESTINATION)}
    slots = [k for k in positional if k not in named]
    return out + list(zip(slots, places)) if len(places) <= len(slots) else None
