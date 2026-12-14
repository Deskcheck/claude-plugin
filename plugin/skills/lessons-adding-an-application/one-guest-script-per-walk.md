---
agent_step: adding-an-application
last_verified: 2026-09-06
---

# An application started by a guest task dies with the task: walk it in one script

When you drive the application by hand in a lane VM, an application started in one scheduled-task script is
gone by the next one: the next step finds a bare desktop, and a sign-in or window check fails with no
diagnostic.

Put the whole walk - start, sign in, navigate, observe, photograph - in one guest script run by one task, as
the runner itself does. Write each step's result to the log, so one run answers every question.
