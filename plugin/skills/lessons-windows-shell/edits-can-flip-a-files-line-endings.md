---
agent_step: windows-shell
last_verified: 2026-10-20
---

# An edit can flip a whole file's line endings, and grep cannot see it

One Edit tool call has converted a whole file to LF, and another a whole file to CRLF; nothing reported either.
Git Bash's `sed -i` on a CRLF file strips every CR (measured 2026-10-20). An encoding guard that checks only
the byte-order mark passes such a file, the build passes, and the commit carries a whole-file diff that hides
the real change.

Do not ask `grep` about CR bytes in Git for Windows' bash: `grep -c $'\r'` counted 2 on a two-line file with
no CR at all (measured 2026-10-20), and `grep -q $'\r'` has answered yes on such a file. Count the CR bytes
and compare them with the line count instead. Suspect this whenever a diff is far larger than the edit, edit
CRLF files with the Edit tool or a script that writes bytes, and check the file afterwards. Does the file have
Windows line endings?

<!-- check: git-bash; yes: "a\r\nb\r\n"; no: "a\nb\n" -->
```bash
[ "$(tr -cd '\r' < <file> | wc -c)" -gt 0 ] && echo yes || echo no
```

<!-- check: powershell; yes: "a\r\nb\r\n"; no: "a\nb\n" -->
```powershell
if ([IO.File]::ReadAllText(<file>).Contains("`r")) { 'yes' } else { 'no' }
```

`git ls-files --eol <file>` also shows both the index and the working-tree endings.
