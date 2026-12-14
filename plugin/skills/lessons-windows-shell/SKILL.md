---
name: lessons-windows-shell
description: Use when working in the Windows shell - running commands through the Bash or PowerShell tool, writing PowerShell or batch scripts, editing files whose line endings or encoding matter, or using git across worktrees. Traps that fail silently - line endings, BOMs and code pages, Windows PowerShell 5.1 quirks, Git Bash quoting, PATH, elevation, and shared git state.
---

# Lessons: working in the Windows shell

What maintainers learned the hard way in the Windows shell: each of these failed silently at least once -
the command exited 0, the build was clean, or the test passed. Open the lesson files that match what you are
about to run or edit before you run or edit it: a line here is only the lesson's summary, and its file holds
what to do.

## Line endings and encodings

- [An edit can flip a whole file's line endings, and grep cannot see
  it](edits-can-flip-a-files-line-endings.md) - an Edit call or `sed -i` can convert the whole file, and `grep
  $'\r'` cannot tell; count the CR bytes.
- [A byte-order mark on a file that should have none is the mark of a PowerShell
  round-trip](a-stray-bom-is-the-mark-of-a-powershell-round-trip.md) - when the convention is "no BOM", a BOM
  that appears means a text cmdlet rewrote the file.
- [Never round-trip a file through Get-Content and Set-Content in Windows
  PowerShell](never-round-trip-text-through-get-content-and-set-content.md) - 5.1 reads BOM-less UTF-8 as ANSI
  and writes ANSI by default, so the round-trip double-encodes.
- [Windows PowerShell 5.1 reads a BOM-less script as ANSI](powershell-5-1-reads-a-bom-less-script-as-ansi.md)
  - keep scripts ASCII or UTF-8 with a BOM; one em dash otherwise turns into mojibake.
- [Non-Latin text from a redirected Windows PowerShell shows as question
  marks](non-latin-output-needs-a-utf8-console.md) - a redirected 5.1 prints in the code page it started with;
  start it under `chcp 65001`.

## Windows PowerShell 5.1

- [Write scripts for Windows PowerShell 5.1, not PowerShell 7](write-for-windows-powershell-5-1.md) - no `&&`,
  `||`, ternary, `??` or `?.`: each is a parse error that stops the whole script.
- [Add-Type in Windows PowerShell 5.1 compiles C# 5](add-type-compiles-csharp-5.md) - `out _`, `out var`,
  `$"..."` and other newer C# fail to compile there.
- [A failed PowerShell call does not stop the next
  line](a-failed-powershell-call-does-not-stop-the-next-line.md) - a throwing method leaves `$null`, and the
  next write empties the file; build the content first.
- [Redirecting a native program's stderr in Windows PowerShell can fake a
  failure](native-stderr-redirects-fake-a-failure.md) - `2>&1` turns stderr into errors, and under `Stop` even
  `2>$null` throws; read `$LASTEXITCODE`.
- [A script parameter named -Db collides with -Debug](a-parameter-named-db-collides-with-debug.md) - the
  advanced function fails at binding, before its body runs, with no output at all.
- [A PowerShell function returns every bare value it emits, not only its
  return](a-function-returns-every-bare-value.md) - a diagnostic string becomes part of the result and turns a
  number into an array.
- [PowerShell variable names are case-insensitive](powershell-variable-names-are-case-insensitive.md) - `$Oe`
  and `$oe` are the same variable; dot-sourced scripts share one scope.
- [Protect an array with the unary comma or with @(), not both](wrap-an-array-once.md) - `, $rows` wrapped in
  `@()` counts an empty result as one row, and `(, $x), $y` wraps `$x` twice.
- [Start-Process -ArgumentList does not quote an element that contains
  spaces](start-process-does-not-quote-arguments.md) - an element with spaces arrives as several arguments;
  quote it yourself.
- [Sort-Object -Unique collapses an ordered dictionary's entries into
  one](sort-object-unique-collapses-dictionary-entries.md) - it cannot see the keys and returns one entry;
  convert to objects with named properties first.
- [Index a CIM result explicitly before you use it](index-every-cim-result.md) - one or several objects come
  back; `@(...)[0]` it, or get an error that looks like a namespace bug.
- [Over PowerShell Direct, some cmdlets answer nothing](powershell-direct-answers-differ.md) - a fresh
  scheduled task's info is empty and `Select-String` output is blank; poll and stringify.
- [Windows ships Pester 3.4, which cannot run Pester 5 tests](windows-ships-pester-3-4.md) - the built-in
  module fails Pester 5 files with syntax errors; import Pester 5 by version.
- [Invoke-Pester overwrites the caller's $p and $d](invoke-pester-overwrites-the-callers-p-and-d.md) - a
  `finally` that put a file back through `$p` wrote into Pester's own install and broke every gate; restore
  files with git only when they had no uncommitted edits, else from a temp copy.
- [One unbalanced quote in a script read from stdin swallows the rest, and the job exits
  0](an-unbalanced-quote-in-a-stdin-script-exits-0.md) - a CI job stayed green for a week while running
  nothing; read the log for the test count.
- [A switch given twice makes PowerShell refuse the whole
  call](a-switch-given-twice-refuses-the-whole-call.md) - exit 1 and no run; check that the settings do not
  pass a flag already before you add it.

## Git Bash, cmd and the agent's own tools

- [Do not pass a non-trivial script through a heredoc or python
  -c](heredocs-and-python-c-mangle-backslashes.md) - escapes and backticks change on the way in, and the
  script reports success anyway.
- [From Git Bash, cmd /C is rewritten into a path; an empty build log is a failed
  call](cmd-c-from-git-bash-needs-a-double-slash.md) - MSYS turns `/C` into a path and cmd starts
  interactively, exit 0; use `cmd //C` and read the log.
- [Run a batch file by its full path](run-a-batch-file-by-its-full-path.md) - the agent shell sets
  `NoDefaultCurrentDirectoryInExePath`, so cmd does not find a bare name in the current folder.
- [In cmd, `if not exist X echo msg & exit /b 1` is correct](cmd-if-ampersand-exit-is-correct.md) - `&`
  belongs to the `if` body, so `exit` runs only when the condition holds; leave it.
- [A proof that copies a file elsewhere must copy it back](a-proof-that-copies-a-file-must-copy-it-back.md) -
  the fixed copy landed in the test framework and the mutant was committed; diff and hash before committing.
- [An elevated Git Bash hands down backup and restore privileges; a Deny rule does not
  hold](git-bash-hands-down-backup-and-restore.md) - a delete an ACL denies goes through from the Bash tool
  and is refused from the PowerShell tool; compare `whoami /priv` before calling a test flaky.
- [Never search from a drive root or the user-profile root](search-a-named-folder-never-a-drive-root.md) -
  root searches time out and once held millions of handles; name the narrowest folder first.
- [Run wait and polling loops in the background, not as a foreground sleep](run-waits-in-the-background.md) -
  foreground polling blocked sessions for 57 hours in a month; background it and give it a deadline.
- [Size a repository folder with git ls-files, never du](size-a-folder-with-git-ls-files.md) - `du` counts
  ignored build output; sum the tracked files.

## Processes, paths and the machine

- [Diagnose PATH from the registry, never from a long-lived shell](diagnose-path-from-the-registry.md) - a
  session's shell keeps its start-up PATH; read the registry, and call versioned tools by full path.
- [Python cannot open a path longer than 260 characters](python-cannot-open-paths-over-260-characters.md) -
  Git Bash lists the file and Python says it does not exist; prefix the absolute path with `\\?\`.
- ["Could not create output file" for an exe means the exe is running](a-locked-exe-is-not-a-compile-error.md)
  - the running app holds the exe; build to another output folder instead of killing it.
- [A build that succeeds in two seconds may have built
  nothing](a-build-that-succeeds-in-seconds-may-have-built-nothing.md) - a Community Edition compiler refuses
  and exits 0; check which compiler ran and the binary's time.
- [An install that needs elevation fails or waits on a prompt nobody
  sees](an-install-that-needs-elevation-waits-on-a-hidden-prompt.md) - the agent cannot answer UAC; hand
  elevated steps to the developer, or run a per-user install as invoker.
- [A test that loads a keyboard layout must unload it](a-test-that-loads-a-keyboard-layout-must-unload-it.md)
  - the layout stays in the session's switcher until sign-out; unload what the fixture added.
- [When every agent session slows down, check the kernel paged pool
  first](when-every-session-slows-check-the-paged-pool.md) - a handle leak made every process start slow; read
  the pool and the top handle holders first.

## Git, worktrees and sessions

- [Review ignore rules against what they hide](review-ignore-rules-against-what-they-hide.md) - a broad
  pattern drops new source files while old ones stay tracked; list what is ignored.
- [EnterWorktree branches off the remote default branch and brings only tracked
  files](enterworktree-starts-from-the-default-branch.md) - it starts from `origin/<default>`, not your
  branch, and leaves ignored local configuration behind.
- [A worktree-isolated session runs git only in its own
  worktree](the-isolation-guard-keeps-git-in-your-own-worktree.md) - the guard refuses git in a sibling
  worktree, for subagents too; enter each worktree yourself.
- [Switching worktrees while a subagent works disrupts it](switching-worktrees-disrupts-running-subagents.md)
  - subagents share the parent's worktree binding; switch before or after their active phase.
- [In a worktree, a dirty tracked file you did not edit is a build
  artifact](a-dirty-file-you-did-not-edit-is-a-build-artifact.md) - a build rewrote it; compare with the main
  checkout and never stage it.
- [Agents that share one worktree never discard a whole
  file](agents-sharing-a-worktree-never-discard-a-whole-file.md) - a reviewer's `git checkout --` silently
  undid an implementer's edit; read, do not restore.
- [The git stash stack is shared by every worktree of a
  repository](the-stash-stack-is-shared-by-every-worktree.md) - a bare `git stash pop` can take another
  session's changes; tag, apply by hash, drop by tag.
- [Run a repeated build-and-verify cycle inline, not as a chain of subagents](run-a-repeated-cycle-inline.md)
  - chained subagents re-read everything each step; inline was about twice as fast.
- [A clean merge is not a correct merge: build and test what the merge
  touched](a-clean-merge-is-not-a-correct-merge.md) - an auto-merged file did not compile; build what the
  merge touched and find which side owns a red.

## CI

- [Read the branch's pipeline after each push, once it has
  finished](read-the-branch-pipeline-once-it-has-finished.md) - a "running" read is not a read; a red job is
  the current task's finding.
