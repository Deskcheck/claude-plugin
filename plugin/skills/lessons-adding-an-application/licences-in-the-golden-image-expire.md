---
agent_step: adding-an-application
last_verified: 2026-09-27
---

# A licence in the golden image keeps counting down: record when it lapses

An Office installed with a volume (KMS client) key and no reachable KMS host runs on a grace period, and the
clock lives in each clone's own writable layer, not in the read-only golden image. When it lapses, a COM
import through Office fails; an application that swallows the error makes the whole suite red with a symptom
that points at the application. One MAK key across several clones binds to each clone's hardware id, so it
costs a seat per clone or keeps drifting out.

When you seal the golden image, write down every licence's end date (Office, Windows, any licensed
component). To extend a grace period, rearm inside each clone and re-take its `golden-idle` checkpoint; for a
real fix, activate (a reachable KMS host, or a MAK key) and re-take the checkpoints. Read the state over
PowerShell Direct with `cscript OSPP.VBS /dstatus`, piped through `[string]`: `Select-String` output comes
back blank over remoting.
