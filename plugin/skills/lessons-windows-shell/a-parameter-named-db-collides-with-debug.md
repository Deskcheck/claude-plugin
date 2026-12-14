---
agent_step: windows-shell
last_verified: 2026-10-20
---

# A script parameter named -Db collides with -Debug

A `param()` block with any `[Parameter(...)]` attribute makes the script an advanced function, which gains the
common parameters, and `db` is `-Debug`'s alias. A parameter named `-Db` then fails at binding: "The
parameter 'Db' cannot be specified because it conflicts with the parameter alias of the same name for
parameter 'Debug'" (measured 2026-10-20). The body never runs, so there is no output, no file and no exit
code; run from a scheduled task it looks exactly like a task that never started. A `*>&1` redirect on the call
does not catch it.

Fix: never name a parameter after a common-parameter alias (`db`, `vb`, `ea`, `ev`, `ov`, `ob`, `wa`, `wv`,
`cf`, `proga`); use `-Database`. Invoke a new script once on the host before you hand it to a guest, inside
`try`/`catch` that prints `$_.Exception.Message`; a parse check alone does not find this.
