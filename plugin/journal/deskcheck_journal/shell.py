"""A shell command line as the Journal's hooks read it.

split(command, dialect) -> [Segment]. A segment is one simple command: its words with the quotes
removed, its redirections, and the operator that ends it (`&&`, `||`, `;`, `|`, `&`, a newline, or
'' at the end - a `;` or newline that nothing follows is ''). Text inside quotes, a PowerShell
here-string (`@'...'@`, `@"..."@`) and a `$( ... )` (its own quotes and heredocs honoured) stay
inside their word and are never an operator; a `#` comment and a heredoc body are dropped;
`cmd /C "..."`, `bash -c '...'` and `powershell [-Command] "..."` are opened into their own
segments, which inherit the wrapper's redirections.

The dialect is the shell that reads the text: `bash` (the Bash tool), `powershell` (the PowerShell
tool) or `cmd` (inside `cmd /C`). Only bash takes `\\` as an escape - inside double quotes, and
outside quotes before a quote, `$`, an operator, a parenthesis or a blank (any other `\\` stays, for Windows
paths); only cmd takes `^` as an escape and has neither `#` comments, single quotes nor a `;`
operator; PowerShell escapes with a backtick, doubles a quote inside a quoted string and starts a
new word at a glued `(` or `)`, a `{` that starts a word or is glued to a command's first word
(`try{`, `1|%{`) or to a parameter or a type (`-ScriptBlock{`, `catch [Exception]{`), and a
`}` that closes no brace kept inside a word (`@{ a = 1 }`). Bash braces
are blocks only in command position (after `time` and `name ()` too). Shell keywords (`if`, `then`, `do`, `!`, ...)
lead a command, and a lone `fi` / `done` / `esac` is dropped (its redirections kept); a segment
in a conditional, loop, `case` or function body, or any PowerShell brace but a `$?` check, is
marked `block`. `cmd /C` gets its words back as the caller's shell passes them (a word with a
blank in quotes), then drops the line's first quote and its last, as cmd does - not the two
around a lone executable file with a blank that exists (`cmd /c "C:\\Program Files\\x.exe" a`,
a relative one taken from the payload's cwd); a word keeps whether it was quoted (cmd's
`start "title"`). A bash array's `a=(x y)` is words, not a subshell; words grow in place,
so a long one costs linear time. For the guard (`statements`) a PowerShell statement is opened too: the
command behind an assignment, a cast, `return` or `if (` is the segment's program (_open_statement). Good enough
for the command lines an Agent writes - it is not a shell, and a hook that uses it must still fail open.
"""
import os
import posixpath
import re

from . import pathgate, pstable  # stdlib only

MAX_DEPTH = 3
LEADERS = ("call", "exec", "command", "time", "nohup", "env")
# Shell keywords that lead a command (not in cmd); a segment of only `fi` / `done` / `esac` ends
# a block and is dropped.
KEYWORDS = ("if", "then", "else", "elif", "while", "until", "do", "!")
CLOSERS = ("fi", "done", "esac")
BASH_OPENERS = ("if", "while", "until", "for", "select", "case")
BASH_BODIES = ("then", "else", "elif", "do")
# PowerShell 5.1 has no `&&`: `A; if ($?) { B }` is its `A && B`.
SUCCESS_CHECKS = (["if", "$?"], ["if", "$lastexitcode", "-eq", "0"])
WRAPPERS_C = ("bash", "bash.exe", "sh", "sh.exe", "zsh", "dash")
POWERSHELL = ("powershell", "powershell.exe", "pwsh", "pwsh.exe")
CMD = ("cmd", "cmd.exe")
ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*=")
ARRAY = re.compile(r"[A-Za-z_]\w*(?:\[[^\]]*\])?\+?=")  # bash `a=(`, `a+=(`, `a[1]=(`
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([\w.-]+)\1")
HERESTRING = re.compile(r"@(['\"])[ \t]*\r?\n")
# What a PowerShell assignment sets, the blanks between its words taken out: `$x`, `$a.b[0]`, `[string]$x`,
# `[Console]::Title`, several with commas.
_TYPE = r"\[[\w.,+\[\]]+\]"
_TARGET = r"(?:(?:%s)?\$(?:\{[^}]*\}|[\w:]+)|%s::\w+)(?:\.\$?\w+|\[(?:[^\[\]]|\[[^\[\]]*\])*\])*" % (_TYPE, _TYPE)
TARGETS = re.compile(_TARGET + "(?:," + _TARGET + ")*")
CAST = re.compile(_TYPE)
TYPED = re.compile(r"(^|,)%s(?=\$)" % _TYPE)  # a target's type
TARGET_WORDS = 16  # the words an assignment's targets may take (`$a[$i + 1], $b`)
TARGET_LETTERS = 2048  # and their letters: a longer index is no target anybody writes
CONTINUES = ("else", "elseif", "catch", "finally")  # they go on with the statement before a newline
CONDITIONS = ("if", "elseif", "while", "until", "-not", "!")  # they stand before a command and keep its output
STATEMENTS = CONDITIONS + ("return", ".")  # what stands before a command
DURATION = re.compile(r"^\d+(?:\.\d+)?[smhd]?$")
# powershell.exe / pwsh options that take a value, and those after which no command follows.
PS_VALUE = ("-executionpolicy", "-windowstyle", "-outputformat", "-inputformat", "-version",
            "-configurationname", "-psconsolefile", "-workingdirectory", "-settingsfile",
            "-custompipename")
# Their short aliases: -ep / -ex ExecutionPolicy, -w WindowStyle, -wd WorkingDirectory,
# -v Version, -o / -of OutputFormat, -if InputFormat.
PS_VALUE_ALIASES = ("-ep", "-ex", "-w", "-wd", "-v", "-o", "-of", "-if")
PS_NO_COMMAND = ("-file", "-encodedcommand")


def dialect_of(tool):
    """The dialect a Claude Code tool's command is written in (the Monitor tool's runs in the Bash tool's shell)."""
    return "powershell" if tool == "PowerShell" else "bash"


class Segment:
    """One simple command. `block`: it sits in a conditional or loop body (`then`, `else`,
    `do`, a PowerShell `if (...) { }` other than a `$?` check), so it may not have run.
    `detached`: a `start` without `/wait` launched it, so its exit code is never seen.
    `inverted`: a `!` stood before the wrapper that runs it. `depth`: how many subshells
    (`( ... )`, a `bash -c` / `cmd /C` / `powershell` line) it runs in - a `cd` there ends
    with them. `opens`: how many of them start right before it - a sibling subshell
    starts where its parent's cwd is, not where the previous one left it.
    An opened PowerShell statement's (_open_statement): `text`: its value starts with a string, so nothing in it is a
    command; `aside`: the pipelines that start here and whose output goes into a variable, a condition or `[void]`, not
    to the pipe around them, the outer one first, each [level, the variables it sets (lower case; None: a condition),
    whether one keeps what it had (`+=`)]; `shut`: how many of the open ones end right after it (_extents). That is read
    from the open braces and parentheses: `level` the open `{` at its first word, `low` the fewest of both between it and
    the next segment, `cut` the last separator there ("": only a brace or a parenthesis)."""
    __slots__ = ("words", "redirects", "sep", "dialect", "block", "detached", "inverted",
                 "depth", "opens", "text", "aside", "shut", "level", "low", "cut")

    def __init__(self, dialect="bash"):
        self.words, self.redirects, self.sep, self.dialect = [], [], "", dialect
        self.block = self.detached = self.inverted = self.text = False
        self.aside, self.cut = [], ""
        self.depth = self.opens = self.shut = self.level = self.low = 0

    @property
    def argv(self):
        """The words from the program on: leading VAR=x assignments, `call`-like words, shell
        keywords (not in cmd), `timeout N` and `start /wait` (its options before the program)
        off."""
        return self._argv(False)

    @property
    def launched(self):
        """argv with `start` opened whatever `/wait` says: the program it launches (the guard
        refuses what a detached command would do too)."""
        return self._argv(True)

    @property
    def negated(self):
        """A `!` among the words before the program (`then ! msbuild`), or before the
        wrapper that runs it (`! cmd /c "msbuild x"`)."""
        return self.inverted or "!" in self.words[:len(self.words) - len(self.argv)]

    def _argv(self, open_start):
        if self.text:
            return []
        words = list(self.words)
        while words:
            low = words[0].lower()
            if ASSIGNMENT.match(words[0]) or low in LEADERS or \
                    (low in KEYWORDS and self.dialect != "cmd"):
                words.pop(0)
            elif low in ("timeout", "timeout.exe"):
                k = _after_timeout(words)
                if k is None:  # Windows' `timeout /t 10` waits and runs nothing
                    break
                words = words[k:]
            elif low in ("start", "start.exe"):
                k, options, title = 1, [], self.dialect == "powershell"  # Start-Process: none
                while k < len(words):
                    if words[k].startswith("/") or words[k] == "":
                        options.append(words[k].lower())
                        k += 2 if words[k].lower() == "/d" else 1
                    elif not title and getattr(words[k], "quoted", False) and \
                            k < len(words) - 1:  # cmd's start: a quoted first word is the
                        title, k = True, k + 1  # window title
                    else:
                        break
                if "/wait" not in options and not open_start:  # `start x /wait` does
                    break  # not wait
                words = words[k:]
            else:
                break
        return words

    @property
    def program(self):
        """The program word's file name, lower case ('' for none): `tests\\bin\\Unit_Tests.exe` ->
        `unit_tests.exe`."""
        return program_name(self.argv)

    @property
    def launched_program(self):
        """The program word of `launched`."""
        return program_name(self.launched)

    def __repr__(self):
        return "Segment(%r, %r, %r)" % (self.words, self.redirects, self.sep)


def program_name(argv):
    return re.split(r"[\\/]", argv[0])[-1].lower() if argv else ""


def _after_timeout(words):
    """The index of the command after GNU `timeout [-k T] [-s SIG] DURATION`, else None."""
    k = 1
    while k < len(words) and words[k].startswith("-"):
        k += 2 if words[k] in ("-k", "-s", "--kill-after", "--signal") else 1
    if k < len(words) - 1 and DURATION.match(words[k]):
        return k + 1
    return None


def _heredoc_bodies(text, i, delimiters):
    """The index after the heredoc bodies that start at text[i], one per delimiter."""
    n = len(text)
    for delimiter in delimiters:
        while i < n:
            end = text.find("\n", i)
            end = n if end < 0 else end
            line, i = text[i:end], end + 1
            if line.strip() == delimiter:
                break
    return min(i, n)


def _double_quoted(text, i, dialect):
    """(content, index after the closing quote) of the double-quoted string at text[i]."""
    buf, i, n = [], i + 1, len(text)
    while i < n:
        ch = text[i]
        if dialect == "bash" and ch == "\\" and text[i + 1:i + 2] in ('"', "\\", "$", "`"):
            buf.append(text[i + 1])
            i += 2
        elif dialect == "powershell" and ch == "`" and i + 1 < n:
            buf.append(text[i + 1])
            i += 2
        elif ch == '"' and text[i + 1:i + 2] == '"':  # cmd's and PowerShell's doubled quote
            buf.append('"')
            i += 2
        elif ch == '"':
            return "".join(buf), i + 1
        elif ch == "$" and text[i + 1:i + 2] == "(" and dialect != "cmd":
            end = _substitution_end(text, i + 1, dialect)
            buf.append(text[i:end])
            i = end
        else:
            buf.append(ch)
            i += 1
    return "".join(buf), n


def _substitution_end(text, i, dialect):
    """The index after the `)` that closes the `(` at text[i]: quotes, heredocs and nested
    parentheses inside it are honoured."""
    depth, n, heredocs = 0, len(text), []
    while i < n:
        c = text[i]
        if c == "'":
            end = text.find("'", i + 1)
            i = n if end < 0 else end + 1
            continue
        if c == '"':
            i = _double_quoted(text, i, dialect)[1]
            continue
        if c == "\\" and dialect == "bash":
            i += 2
            continue
        if text.startswith("<<", i) and not text.startswith("<<<", i):
            m = HEREDOC.match(text, i)
            if m:
                heredocs.append(m.group(2))
                i = m.end()
                continue
        if c == "\n" and heredocs:
            i = _heredoc_bodies(text, i + 1, heredocs)
            heredocs = []
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def _command_position(tokens):
    """Whether the next word would start a command: after an operator or a brace, a keyword,
    a function's `name()` or `function name`; a redirection and its target are skipped."""
    k = len(tokens) - 1
    while k >= 0:
        kind, value = tokens[k]
        if kind in ("op", "brace", "paren"):
            return True
        if kind == "redir":
            k -= 1
        elif k > 0 and tokens[k - 1][0] == "redir":
            k -= 2
        else:
            return value in KEYWORDS or value in BASH_BODIES or value.endswith("()") or \
                value == "time" or (k > 0 and tokens[k - 1] == ("word", "function"))
    return True


def _is_brace(text, i, word, tokens, dialect, literal=0):
    """Whether the `{` / `}` at text[i] opens or closes a block. Bash: a reserved word, so
    only in command position (after `time` and `name ()` too), `{` before a blank
    (`{a,b}`, `echo {` are words). PowerShell: `{` at the start of a word, or glued to
    the command's first word (`try{`, `1|%{`, `else{`, `$sb={`); any other glued `{` is a
    letter (`--format={%H}`, `a{b}c`, `@{a=1}`), and a `}` closes it, not a block: one
    inside its word, or a free one while `literal` such braces are open (`@{ a = 1 }`)."""
    if dialect == "bash":
        if word is not None or not _command_position(tokens):
            return False
        return text[i] == "}" or text[i + 1:i + 2] in (" ", "\t", "\n", "\r", "")
    if dialect == "powershell":
        if text[i] == "{":
            first = not tokens or tokens[-1][0] in ("op", "brace")
            glued = "".join(word or [])  # `-ScriptBlock{`, `catch [Exception]{`
            return word is None or (first and (not word or word[-1] != "@")) or \
                bool(re.fullmatch(r"-[A-Za-z_]\w*|\[[\w.]+(?:\[\])?\]", glued))
        if word is None:
            return not literal
        return "".join(word).count("{") <= "".join(word).count("}")
    return False


class Word(str):
    """A word; `quoted` when a quote was part of it (cmd's `start "title"`), `called` when PowerShell's call operator
    `&` stood before it (`& "tool.exe"` runs a program; a lone `"text"` is only a string), `inside` when a `{` stood
    between the two (`& { $x = a }`: the block is called, not the word), `grouped` when a PowerShell
    `(` (a group, `@(...)`, a glued `a(`) stood right before it: the group's command runs.
    Further notes on a PowerShell word serve the guard's second reading only (pstable); no token depends on them:
    `commas` tells for each `,` in it whether it separates a list's items (an unquoted one), `leads` / `trails` that it
    starts / ends with such a comma, `string` that it starts with a quote, `nested` that it stands in a parenthesis, is
    glued to one or stands right before one."""
    quoted = called = inside = grouped = leads = trails = string = nested = False
    depth = 0  # PowerShell's open `(` where it stands
    commas = None  # None: a word made elsewhere, every comma may separate

    def like(self, text):
        """`text` in this word's place: a variable in it replaced (guard._expand)."""
        word = Word(text)
        word.quoted, word.nested, word.depth = self.quoted, self.nested, self.depth
        word.leads, word.trails, word.string = self.leads, self.trails, self.string
        if self.commas is not None and text.count(",") == len(self.commas):
            word.commas = self.commas
        return word

    def after(self, count):
        """The word without its first `count` letters."""
        word = self.like(self[count:])
        word.leads, word.string = False, True
        if self.commas is not None:
            word.commas = self.commas[self[:count].count(","):]
        return word

    def items(self):
        """The texts between its separating commas."""
        if self.commas is None:
            return self.split(",")
        out, start, comma = [], 0, -1
        for separates in self.commas:
            comma = self.index(",", comma + 1)
            if separates:
                out.append(self[start:comma])
                start = comma + 1
        return out + [self[start:]]


def _grown(word, letters):
    """`word` with `letters` added in place (a new list for None): the lexer stays linear
    on a long word."""
    if word is None:
        word = []
    word.extend(letters)
    return word


def _lex(text, dialect="bash", marks=None):
    """[(kind, value)]: ('word', Word) | ('op', o) | ('redir', r). `marks` (a list) gets, per token, PowerShell's
    open `(` where it stands."""
    tokens, heredocs, word, i, n = [], [], None, 0, len(text)
    quoted, literal, array, cases = False, 0, 0, 0
    called = inside = False  # the next word follows PowerShell's call operator, and a `{` after it
    grouped = False  # the next word follows a PowerShell `(`
    parens = [None, 0]  # the word, its open unquoted `(` (a quoted one is a letter)
    commas, quotes = set(), set()  # where the word's unquoted commas stand, where a quote opened
    depth, left = 0, False  # PowerShell's open `(`; whether a `)` stood right before this place
    glued = 0  # 1 while the word an opening `(` is glued to is flushed: that word stands outside it

    def flush():
        nonlocal word, quoted, cases, called, inside, grouped, left
        nested, left = depth > 0 or left, False
        if word is not None:
            value = Word("".join(word))
            if dialect == "powershell":
                value.commas = tuple(k in commas for k, c in enumerate(word) if c == ",")
                value.leads = 0 in commas and 0 not in quotes
                value.trails = len(word) - 1 in commas and len(word) not in quotes
                value.nested, value.string = nested, 0 in quotes
                value.depth = depth - glued
            commas.clear()
            quotes.clear()
            value.quoted, value.called, value.inside, called, inside = quoted, called, inside, False, False
            value.grouped, grouped = grouped, False
            if not quoted and value in ("case", "esac") and _command_position(tokens):
                cases += 1 if value == "case" else -1  # a bash `case` is open
            tokens.append(("word", value))
            word, quoted = None, False

    def letter(c):
        """Adds an unquoted letter to the word, counting its `(` and `)`."""
        nonlocal word
        word = _grown(word, [c])
        if c == ",":
            commas.add(len(word) - 1)
        if c in "()":
            if parens[0] is not word:
                parens[:] = [word, 0]
            parens[1] += 1 if c == "(" else -1

    def balanced():
        """Whether the word's own unquoted `(` are all closed (`x=$(pwd)`, `a=(x)`;
        `'('`)."""
        return parens[0] is not word or parens[1] <= 0

    while i < n:
        if marks is not None:
            marks.extend([depth] * (len(tokens) - len(marks)))
        if text[i] in "'\"" and not (dialect == "cmd" and text[i] == "'"):
            quoted = True
            quotes.add(len(word or ()))
        c = text[i]
        if c in " \t\r":
            flush()
            i += 1
        elif c == "\n":
            flush()
            tokens.append(("op", "\n"))
            i = _heredoc_bodies(text, i + 1, heredocs)  # a body is data, up to its delimiter
            heredocs = []
        elif c == "#" and word is None and dialect != "cmd":
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif c == "@" and word is None and HERESTRING.match(text, i):
            quote = text[i + 1]
            start = HERESTRING.match(text, i).end()
            m = re.compile(r"\r?\n" + re.escape(quote) + "@").search(text, start)
            end = m.start() if m else n
            word = list(text[start:end])
            quotes.add(0)  # a string to pstable; `quoted` stays as it was
            i = m.end() if m else n
        elif c == "^" and dialect == "cmd":
            if text[i + 1:i + 2] == "\n":
                i += 2
            else:
                word = _grown(word, list(text[i + 1:i + 2]))
                i += 2
        elif c == "`" and dialect == "powershell":
            if text[i + 1:i + 2] not in ("\n", ""):
                word = _grown(word, [text[i + 1]])
            i += 2
        elif c == "\\" and dialect == "bash" and text[i + 1:i + 2] == "\n":
            i += 2  # a line continuation
        elif c == "\\" and dialect == "bash" and text[i + 1:i + 2] and \
                text[i + 1] in "'\"`$;&|<>() \t\\!":
            word = _grown(word, [text[i + 1]])  # An escaped quote, operator, parenthesis
            i += 2  # (find's `\(`), `!` (find's `\!`) or `\` is a letter; any
            # other backslash stays (Windows paths: docs\x)
        elif c == "'" and dialect != "cmd":
            buf, i = [], i + 1
            while i < n:
                if text[i] == "'" and dialect == "powershell" and text[i + 1:i + 2] == "'":
                    buf.append("'")
                    i += 2
                elif text[i] == "'":
                    i += 1
                    break
                else:
                    buf.append(text[i])
                    i += 1
            word = _grown(word, buf)
        elif c == '"':
            content, i = _double_quoted(text, i, dialect)
            word = _grown(word, list(content))
        elif c == "$" and text[i + 1:i + 2] == "(" and dialect != "cmd":
            j = _substitution_end(text, i + 1, dialect)  # $( ... ) stays inside its word
            word = _grown(word, list(text[i:j]))
            i = j
        elif c == ">" or (c == "&" and text[i + 1:i + 2] == ">") or \
                (c in "0123456789*" and word is None and text[i + 1:i + 2] == ">"):
            flush()
            j = i if c == ">" else i + 1
            j += 2 if text[j + 1:j + 2] == ">" else 1
            if text[j:j + 1] == "&":  # 2>&1, >&2: a copy of a stream, not a file
                j += 1
                while j < n and (text[j].isdigit() or text[j] == "-"):
                    j += 1
            else:
                if text[j:j + 1] == "|":  # bash's >| writes past noclobber
                    j += 1
                tokens.append(("redir", text[i:j]))
            i = j
        elif c == "<":
            flush()
            if text[i:i + 3] == "<<<":
                tokens.append(("redir", "<<<"))
                i += 3
            elif text[i:i + 2] == "<<":
                m = HEREDOC.match(text, i)
                if m:
                    heredocs.append(m.group(2))
                    i = m.end()
                else:
                    i += 2
            else:
                tokens.append(("redir", "<"))
                i += 1
        elif c in "&|" or (c == ";" and dialect != "cmd"):  # Cmd has no `;` operator
            two = text[i:i + 2]
            if two in ("&&", "||"):
                flush()
                tokens.append(("op", two))
                i += 2
            elif c == "&" and dialect != "cmd" and word is None and \
                    (not tokens or tokens[-1][0] == "op"):
                called = True
                i += 1  # PowerShell's call operator: `& "path\tool.exe" args`
            else:
                flush()
                tokens.append(("op", c))
                i += 1
        elif c == "{" and dialect == "powershell" and word and word[-1] == "$":
            end = text.find("}", i)  # ${env:TEMP}: a variable name, not a block
            end = n if end < 0 else end + 1
            word += list(text[i:end])
            i = end
        elif c in "{}" and _is_brace(text, i, word, tokens, dialect, literal):
            flush()  # a block: `if (...) { msbuild x }`, `{ a; b; }`; PowerShell's may be
            tokens.append(("op", ";"))  # glued: `if($?){msbuild x}`
            tokens.append(("brace", c))
            inside = called
            i += 1
        elif c == "(" and dialect == "bash" and word is not None and len(word) < 256 and \
                ARRAY.fullmatch("".join(word)):
            array += 1  # `a=(x y)`: an array's words, not a subshell
            word = _grown(word, [c])
            i += 1
        elif c == ")" and dialect == "bash" and array:
            array -= 1  # the array's `)`, glued (`y)`) or not (`y )`)
            if word is not None:
                word = _grown(word, [c])
            i += 1
        elif c == "(" and dialect == "bash" and word is None and tokens and \
                tokens[-1][0] == "word" and re.match(r"\(\s*\)", text[i:]):
            name = Word(tokens[-1][1] + "()")  # `f ()` / `f ( )`: a function's name
            name.quoted = tokens[-1][1].quoted
            tokens[-1] = ("word", name)
            i += re.match(r"\(\s*\)", text[i:]).end()
        elif c in "()" and (word is None or dialect == "powershell"):
            subshell = dialect == "bash" and word is None and cases <= 0
            if dialect == "powershell" and c == "(":  # opened before the flush: a word glued to it is nested
                depth, glued = depth + 1, 1
            flush()  # a subshell or an expression: its commands are read as if unwrapped;
            glued = 0
            if subshell:  # a bash subshell is marked, its `cd` ends at `)`
                tokens.append(("paren", c))
            elif dialect == "powershell" and c == "(":
                grouped = True
                if tokens and tokens[-1][0] == "word":
                    tokens[-1][1].nested = True  # the word right before the parenthesis
            elif dialect == "powershell":
                depth, left = max(depth - 1, 0), True
            i += 1  # in PowerShell a glued `(` starts a new word: `if($?)`, `echo a(1)`
        elif c == ")" and word is not None and balanced():
            flush()  # `(echo a)`; in bash inside a `case` a pattern `a)`, whose command
            if dialect == "bash" and cases > 0:  # follows it (only there)
                tokens.append(("op", ";"))
            elif dialect == "bash":
                tokens.append(("paren", c))
            i += 1
        else:
            if dialect == "powershell" and c in "{}":  # a brace kept as a letter
                literal = literal + 1 if c == "{" else max(literal - 1, 0)
            letter(c)
            i += 1
    flush()
    if marks is not None:
        marks.extend([depth] * (len(tokens) - len(marks)))
    return tokens


def _segments(tokens, dialect="bash", marks=None):
    segments, current, pending = [], Segment(dialect), None
    braces, gap = 0, None  # the open `{`; the last segment while no word has followed it
    # One entry per open block, True for a body that may not run: bash `if` / `while` /
    # `for` open one and `then` / `do` / `else` / `elif` make it a body, `fi` / `done` close
    # it; a `case` is a body whole; a brace opens one and `}` closes it - a body for every
    # PowerShell brace but a `$?` check (a script block, `try`, `ForEach-Object`, `function`)
    # and for a bash function's `name() {`.
    blocks, closed = [], None

    def closer(segment):  # `fi`, `done`: the block's exit code is its last command's,
        return dialect != "cmd" and len(segment.words) == 1 and \
            segment.words[0] in CLOSERS  # redirected or not

    def opens_body(segment):
        words = segment.words if segment is not None else []
        if dialect == "powershell":
            return [w.lower() for w in words] not in SUCCESS_CHECKS
        return bool(words) and (words[-1].endswith("()") or words[0] == "function")

    def append(segment):
        body = False
        if dialect == "bash":
            for word in segment.words:
                low = word.lower()
                if low == "case":
                    blocks.append(True)
                elif low in BASH_OPENERS:
                    blocks.append(False)
                elif low in BASH_BODIES:
                    body = True
                    if blocks:
                        blocks[-1] = True
                elif low not in KEYWORDS and not ASSIGNMENT.match(word):
                    break
        segment.block = body or any(blocks)
        segments.append(segment)

    depth = fresh = 0
    for index, (kind, value) in enumerate(tokens):
        # the open `{` and `(` at this token (a word knows its own: one glued to its `(` stands outside)
        paren = getattr(value, "depth", 0) if kind == "word" else marks[index] if marks else 0
        level = braces + paren
        if kind == "paren":
            depth = depth + 1 if value == "(" else max(depth - 1, 0)
            fresh = fresh + 1 if value == "(" else max(fresh - 1, 0)
            continue
        if not current.words and not current.redirects:
            current.depth = depth  # where its first word stands
            current.opens, fresh = current.opens + fresh, 0
        if kind == "brace":
            if value == "}":
                if blocks:
                    blocks.pop()
                braces, level = max(braces - 1, 0), max(level - 1, 0)
                closed = None
            else:
                blocks.append(opens_body(closed))
                braces += 1
            if gap is not None and level < gap.low:
                gap.low, gap.cut = level, ""
            continue
        if kind == "op" and value not in ("\n", ";"):
            closed = None  # a newline before `{` keeps its opener: `if ($?)` NL `{`
        if kind == "word":
            if not current.words and not current.redirects:
                current.level = braces
                if gap is not None and gap.cut == "\n" and value.lower() in CONTINUES:
                    gap.cut = ""
                if gap is not None and level < gap.low:
                    gap.low, gap.cut = level, ""
                gap = None
            if pending is not None:
                current.redirects.append((pending, value))
                pending = None
            else:
                current.words.append(value)
        elif kind == "redir":
            pending = value
        else:
            pending = None
            # the lexer's own `;` before a brace is no end of a statement
            soft = value == ";" and index + 1 < len(tokens) and tokens[index + 1][0] == "brace"
            if closer(current):
                if blocks:
                    blocks.pop()
                if current.redirects:  # `done < list`, `fi > log`: the redirects stay
                    current.words, current.sep = [], value
                    append(current)
                elif segments:
                    segments[-1].sep = value
                current = Segment(dialect)
            elif current.words or current.redirects:
                current.sep = value
                append(current)
                closed, current = current, Segment(dialect)
                gap, closed.low, closed.cut = closed, level, "" if soft else value
            else:
                if segments and value not in ("\n", ";"):
                    segments[-1].sep = value
                if gap is not None and not soft and level < gap.low:
                    gap.low, gap.cut = level, value
                elif gap is not None and not soft and level == gap.low and not (value == "\n" and gap.cut == "|"):
                    gap.cut = value  # a line may end behind a `|`
    if closer(current):
        if blocks:
            blocks.pop()
        if current.redirects:
            current.words = []
        else:
            current = Segment(dialect)
            if segments:
                segments[-1].sep = ""
    if current.words or current.redirects:
        append(current)
    elif segments and segments[-1].sep in ("\n", ";"):
        segments[-1].sep = ""  # `msbuild x;`, `{ msbuild x }`: nothing follows
    return segments


def _assigned(words):
    """(the targets' text, the operator, the value's words) of the assignment `words` start with, else None."""
    joined = ""
    for k, word in enumerate(words[:TARGET_WORDS]):
        if word.string:
            return None
        cut = -1
        for _ in range(4):  # an index may hold a `=` of its own: `$h['a=b'] = 1`
            cut = word.find("=", cut + 1)
            if cut < 0:
                break
            if len(joined) + cut > TARGET_LETTERS:
                return None
            left = joined + word[:cut]
            targets = re.sub(r"(?:\?\?|[-+*/%])$", "", left)
            if TARGETS.fullmatch(targets):
                rest = words[k + 1:]
                if word[cut + 1:]:
                    value = word.after(cut + 1)
                    # `$x='text'`: the quote is the value's, unless an index may hold it
                    value.string = word.quoted and "[" not in TYPED.sub(r"\1", targets)
                    rest = [value] + rest
                return targets, left[len(targets):], rest
        joined += word
    return None


def _open_statement(segment):
    """Takes what stands before the command off a PowerShell statement, however much of it there is: `$x =` (`+=`, a
    list of targets, a typed one), a cast, `@` or `,` before a parenthesis, the STATEMENTS words. The segment keeps what
    takes its output (`aside`). The words inside a parenthesis that is an argument, and a `$( ... )`, are not opened."""
    words, opened = segment.words, False
    while words:
        first = words[0]
        if first.string or (first.called and not first.inside):
            break
        assigned = _assigned(words) if first[:1] in ("$", "[") else None
        last = segment.aside[-1] if segment.aside else None
        if assigned:
            targets, operator, words = assigned
            named = [t for t in TYPED.sub(r"\1", targets).lower().split(",") if t[:1] == "$"]
            if last is not None and last[1] is not None and opened == "=":  # `$a = $b = x`
                last[1].extend(named)
                last[2] = last[2] or bool(operator)
            else:
                segment.aside.append([segment.level + first.depth, named, bool(operator)])
            opened = "="
            continue
        elif len(words) > 1 and (first.lower() in STATEMENTS or
                                 (words[1].grouped and (first in ("@", ",") or CAST.fullmatch(first.rstrip("@")))) or
                                 (words[1] == "@" and words[2:] and words[2].grouped and CAST.fullmatch(first))):
            low, words = first.lower().rstrip("@"), words[1:]  # `[void]@(x)`
            if low == "[void]":
                segment.aside.append([segment.level + first.depth, [], False])
            elif low in CONDITIONS and not (last is not None and last[1] is None):  # `if (-not (`: one condition
                # it ends at its `)`; `-not $x` with its statement
                segment.aside.append([segment.level + first.depth + bool(words[0].grouped), None, False])
            if low == ".":
                words[0].called = True  # `. "name"` runs it, as `& "name"` does
        else:
            break
        opened = True
    if opened:
        segment.words, segment.text = words, bool(words) and words[0].string and not words[0].called


def _extents(segments):
    """Counts in `shut` the asides that end after each segment of one command line: where the text leaves the level they
    stand at (a `}` or a `)` around them closes), or where a separator other than a pipe stands at that level (a
    newline ends no `$x =` and not what CONTINUES goes on with). What is still open ends with the line."""
    levels = []
    for segment in segments:
        for level, _, _ in segment.aside:
            levels.append(max([level] + levels[-1:]))  # none outlives the one around it
        if segment.aside and not segment.words and segment.cut == "\n":
            segment.cut = ""
        while levels and (segment.low < levels[-1] or (segment.low == levels[-1] and segment.cut not in ("", "|"))):
            levels.pop()
            segment.shut += 1
    if segments:
        segments[-1].shut += len(levels)


def _lone_executable(line, cwd=""):
    """cmd's first rule: exactly two quotes, around a path with a blank and none of
    `&<>()@^|`, that names an existing file - cmd keeps those quotes. A relative path is taken
    from the payload's `cwd`. Anything else loses them (`"del J old.exe"` is a command line; so is a path that does not exist)."""
    m = re.match(r'"([^"]*)"', line)
    if not m or line.count('"') != 2:
        return False
    text = m.group(1)
    if not re.search(r"\s", text) or re.search(r"[&<>()@^|]", text):
        return False
    # cmd's path: a backslash separates folders on every platform the guard runs on.
    path = text.replace("\\", "/")
    path = path if re.match(r"^(?:[A-Za-z]:|/)", path) or not cwd else os.path.join(cwd, path)
    return pathgate.isfile(path)  # a path pathgate refuses is not probed: no executable, so cmd drops the quotes


def _inner(segment, cwd=""):
    """(command text, dialect) a wrapper (cmd /C, bash -c, powershell [-Command]) runs, or
    (None, None)."""
    argv, program = segment.launched, segment.launched_program
    if program in CMD:
        for k, word in enumerate(argv[1:], 1):
            if word.lower() in ("/c", "/k", "//c", "//k"):  # //c: Git Bash's escaped /c
                # The caller quotes a word with a blank - only a blank: PowerShell and Git
                # Bash pass `'&'` bare, so cmd reads it. cmd then drops the
                # line's first quote, when the line starts with one, and its last:
                # `cmd /c "del x" /q` runs `del x /q` - unless, without /S, the line holds
                # just two quotes around an executable with a blank.
                line = " ".join('"%s"' % w if re.search(r"\s", w) else w for w in argv[k + 1:])
                slash_s = any(w.lower() in ("/s", "//s") for w in argv[1:k])
                if line.startswith('"') and (slash_s or not _lone_executable(line, cwd)):
                    line = line[1:]
                    last = line.rfind('"')
                    if last >= 0:
                        line = line[:last] + line[last + 1:]
                return (line, "cmd") if line.strip() else (None, None)
    elif program in WRAPPERS_C:
        for k, word in enumerate(argv[1:], 1):
            if re.fullmatch(r"-[a-z]*c", word):
                rest = argv[k + 1:k + 2]
                return (" ".join(rest), "bash") if rest else (None, None)
    elif program in POWERSHELL:
        k = 1
        def is_command(word):
            return len(word) > 1 and "-command".startswith(word.lower())

        while k < len(argv):
            word = argv[k].lower()
            if not word.startswith("-") or word == "-":  # a positional command, run whole:
                return " ".join(argv[k:]), "powershell"  # its own -C is not -Command
            if is_command(word):
                rest = argv[k + 1:]
                return (" ".join(rest), "powershell") if rest else (None, None)
            if word in ("-e", "-ec", "-f") or any(o.startswith(word) and len(word) > 3
                                                   for o in PS_NO_COMMAND):
                return None, None
            k += 2 if word in PS_VALUE_ALIASES or \
                any(o.startswith(word) and len(word) > 2 for o in PS_VALUE) else 1
    return None, None


def split(command, depth=0, dialect="bash", cwd="", statements=False):
    """[Segment] of a command line, wrappers opened (see the module docstring). `cwd`: where
    a relative lone executable is looked for (the payload's). `statements`: a PowerShell statement is opened to its
    command (the guard's reading; the facts of a run are read without it)."""
    out, marks = [], [] if statements and dialect == "powershell" else None
    segments = _segments(_lex(command or "", dialect, marks), dialect, marks)
    if marks is not None:
        for segment in segments:
            _open_statement(segment)
        _extents(segments)
    for segment in segments:
        inner, inner_dialect = _inner(segment, cwd) if depth < MAX_DEPTH else (None, None)
        opened = split(inner, depth + 1, inner_dialect, cwd, statements) if inner else []
        for s in opened:  # the wrapper's place: in a body, negated, launched by `start`
            s.block = s.block or segment.block  # without /wait
            s.inverted = s.inverted or segment.negated
            s.detached = s.detached or segment.detached or \
                segment.program in ("start", "start.exe")
            s.depth += segment.depth + 1  # the wrapper's shell is a subshell
            s.level += segment.level
        if opened:
            opened[0].aside = segment.aside + opened[0].aside  # the wrapper's asides open first and end last
            opened[-1].shut += segment.shut
            opened[0].opens += segment.opens + 1
            opened[-1].sep = segment.sep
            opened[-1].redirects.extend(segment.redirects)  # `cmd /C "x" > file`
            out.extend(opened)
        else:
            out.append(segment)
    return out



# Git Bash names a drive `/d` (`/d/Work/x`): the one copy of the rule.
BASH_DRIVE = re.compile(r"^/([A-Za-z])(?=/|$)")


def bash_drive(path):
    """A Git Bash drive path (`/d/Work/x`, `/d`) as the drive path it names (`D:/Work/x`, `D:/`); any other text
    unchanged."""
    m = BASH_DRIVE.match(path)
    return m.group(1).upper() + ":" + (path[2:] or "/") if m else path


def resolve(cwd, word):
    """A path word joined onto the directory a `cd` left, forward slashes."""
    path = word.replace("\\", "/")
    if not cwd or re.match(r"^(?:[A-Za-z]:|/|~)", path):
        return path
    return posixpath.normpath(posixpath.join(cwd, path))


class Walker:
    """The directory each segment of a split command runs in. `enter(segment)` before a segment gives its
    directory: a subshell's (or a wrapper shell's) `cd` ends at its `)`, and one that opens starts at its parent's
    directory, not where a sibling left it. `leave(segment)` after it follows `cd` / `Set-Location` / `pushd`,
    `cd -`, `popd` / `Pop-Location`. `norm` shapes each directory a move gives (the guard's `/d/` as `D:/`)."""

    def __init__(self, cwd, norm=lambda path: path):
        self.cwd = self.previous = cwd
        self.norm, self.stack, self.saved = norm, [], []
        self.unread = False  # a move cd_word cannot read: the walk stays where it was, which may be wrong

    def enter(self, segment):
        while len(self.saved) > max(segment.depth - segment.opens, 0):
            self.cwd = self.saved.pop()
        while len(self.saved) < segment.depth:
            self.saved.append(self.cwd)
        return self.cwd

    def leave(self, segment):
        program, argv = segment.program, segment.argv
        if program in CD and argv[1:] == ["-"]:
            self.cwd, self.previous = self.previous, self.cwd  # `cd -`
        elif program in POPS:
            self.cwd, self.previous = (self.stack.pop() if self.stack else self.cwd), self.cwd
        else:
            if program in CD + PUSHES and cd_word(segment) is None:
                self.unread = True
            moved = self.norm(next_cwd(self.cwd, segment))
            if program in PUSHES:
                self.stack.append(self.cwd)
            if moved != self.cwd:
                self.cwd, self.previous = moved, self.cwd
        return self.cwd


# The programs that only move the shell (Walker.leave, cd_word): they run nowhere of their own.
CD = ("cd", "chdir", "set-location", "sl")
PUSHES = ("pushd", "push-location")
POPS = ("popd", "pop-location")


# Set-Location / Push-Location parameters by dialect. Each name is matched whole, as an alias, or as a unique prefix
# of a full name, as PowerShell does; `-Name:value` takes the text after the colon.
PS_FOLDER = ("path", "literalpath")
PS_TAKES_VALUE = ("stackname",) + tuple(name for name, (kind, _) in pstable.COMMON.items() if kind == pstable.VALUE)
PS_SWITCH = ("passthru", "usetransaction", "verbose", "debug")
PS_ALIASES = {"pspath": "literalpath", "lp": "literalpath",
              **{alias: name for name in PS_TAKES_VALUE + ("verbose", "debug") for alias in pstable.COMMON.get(name, ("", ()))[1]}}


def _ps_parameter(word):
    """A PowerShell parameter word's full name (lower case), or None when it names no Set-Location / Push-Location
    parameter or more than one."""
    name = word[1:].split(":", 1)[0].lower()
    if name in PS_ALIASES:
        return PS_ALIASES[name]
    names = PS_FOLDER + PS_TAKES_VALUE + PS_SWITCH
    found = pstable.matches(name, names) if name else []
    return found[0] if len(found) == 1 else None


def _ps_cd_word(argv, push):
    folder, k = None, 1
    while k < len(argv):
        word = argv[k]
        if re.match(r"^-[A-Za-z]", word):
            name = _ps_parameter(word)
            if name is None:
                return None
            if name in PS_FOLDER or name in PS_TAKES_VALUE:
                if ":" in word:
                    value = word.split(":", 1)[1]
                else:
                    k += 1
                    if k >= len(argv):
                        return None
                    value = argv[k]
                if name in PS_FOLDER:
                    if folder is not None:
                        return None
                    folder = value
        elif word == "+" or folder is not None:  # `cd +` (forward in the history); a second folder
            return None
        else:
            folder = word
        k += 1
    if folder is None:
        return "" if push else None  # Push-Location alone stays; Set-Location alone goes home (PowerShell 7)
    return folder or None


def _bash_cd_word(argv, push):
    words, k = argv[1:], 0
    if push:
        if words[:1] == ["-n"]:
            return ""  # `pushd -n dir` only adds to the stack
        return words[0] if len(words) == 1 and not re.match(r"^[-+]", words[0]) else None
    while k < len(words) and re.match(r"^-[LPe@]+$", words[k]):
        k += 1
    if k < len(words) and words[k] == "--":
        k += 1
    rest = words[k:]
    if len(rest) != 1 or (rest[0].startswith("-") and rest[0] != "-"):
        return None  # `cd` alone goes home; two folders or another option: not read
    return rest[0]


def _cmd_cd_word(argv, push):
    words = argv[1:]
    if words and words[0].lower() == "/d":
        words = words[1:]
    return " ".join(words)  # cmd joins unquoted words; `cd` alone only prints the folder


def cd_word(segment):
    """The folder word a `cd` / `Set-Location` / `pushd` segment moves to, read in its own dialect: `""` when it
    moves nowhere (cmd's bare `cd`, `pushd -n`, Push-Location alone), None when the hook cannot read where it goes
    (bash's `cd` alone, two folders, an option or a parameter it does not know). A segment of another program
    moves nowhere (`""`). `cd -` and `popd` are Walker.leave's."""
    argv = segment.argv
    if segment.program not in CD + PUSHES:
        return ""
    push = segment.program in PUSHES
    if argv[1:] == ["-"]:
        return None  # `cd -`: back to the folder before, which only Walker.leave knows
    if segment.dialect == "powershell":
        return _ps_cd_word(argv, push)
    if segment.dialect == "cmd":
        return _cmd_cd_word(argv, push)
    return _bash_cd_word(argv, push)


def next_cwd(cwd, segment):
    """The directory after a `cd` / `Set-Location` / `pushd` segment (cd_word), else `cwd` unchanged: also when
    cd_word cannot read where it goes (Walker.unread says so)."""
    word = cd_word(segment)
    return resolve(cwd, word) if word else cwd
