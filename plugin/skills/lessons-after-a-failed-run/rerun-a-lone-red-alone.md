---
agent_step: after-a-failed-run
last_verified: 2026-09-27
---

# Re-run a lone red, alone, before you investigate it

An environment flake (a window over the application, a focus thief, a sampling race in the harness) fails
one case once, and its report reads as deterministic. Measured: one occluded click failed a whole suite;
that suite alone then passed in full, and the next gate passed every suite on the same commit and the same
exe hash. A harness race failed one case about one run in four at one commit; its re-runs passed.

Fix: run the failing suite on its own, on the same build, before reading code:

```powershell
deskcheck-fleet -Arguments 'run suite <name>'
```

A pass on the same exe hash says the build is not the cause; the same failure at the same step says it is
deterministic and worth the reading. This re-run is a diagnosis, never a way to a green: report both runs.
Under the gate skill, which runs nothing twice after exit 1, report the red and propose the re-run to the
developer; the authoring loop of new-test-case runs it itself before its first fix.
