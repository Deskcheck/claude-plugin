---
agent_step: after-a-failed-run
last_verified: 2026-10-16
---

# A cause or a verdict the recorded facts cannot justify is a question, never a finding

After a failed run the pull is to name a cause: the locator, a race, "flaky", "the environment". A
plausible story that the run's evidence does not show reads as a fact to the person, who then fixes the
wrong thing or files a real defect as noise. The same holds for a verdict: a run whose evidence cannot
justify "passed" has not passed.

Fix: tie each claim in the report to something recorded - the failure line, the picture, the run record,
a host event with its time. What the evidence cannot settle, say as a question or "unknown", with the next
measurement that would settle it (a re-run alone, an event log read, a lane's thumbnail). A step whose
outcome cannot be judged is a skip, not a pass.
