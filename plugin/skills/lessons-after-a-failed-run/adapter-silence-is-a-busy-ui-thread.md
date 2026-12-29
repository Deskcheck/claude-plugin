---
agent_step: after-a-failed-run
last_verified: 2026-12-02
---

# Silence from the in-app adapter means the UI thread is busy, not that the control is gone

An in-app adapter, such as the Delphi VCL one, answers "which control is here?" on the application's UI
thread, so while that thread is busy (a long query, a load, a modal loop of its own) it answers nothing at
all - though the window looks fully painted, and the failure picture shows a normal screen. The runner
words it apart from a miss: `found no answer (app hung or gone: ...)`, or `the application did not answer
/locate within ... (<n> asks)`. Measured: two failures of this kind came from a guard that gave silence 10 s
while the application was busy in a query; the fix was the runner's budget for silence, not the case.

At a case's start the failure goes on with what the runner read when the wait ran out (`when the wait ran
out: ...`): whether the process had ended, the windows Windows marks as not responding or that it marks none,
the processor time the application used, who had the foreground and the free memory, then `it was still
busy with, or hung by, the work before it` unless the process had ended. Windows' not-responding mark covers
only the thread that owns the windows: for Delphi VCL, WinForms and WPF that is the thread the adapter answers
on, for Swing (the event thread beside AWT's message thread) it is not, so there "Windows did not mark" says nothing about the adapter's thread.
In the middle of a case - a `window` or `wait` that ran out, or a key whose application did not answer
steadily - the clause `the application had stopped answering /locate (app hung or gone), so its main thread
was still busy with, or hung by, the action before this wait` is followed by the same facts in parentheses,
read when that one ask ran out (`(when the ask ran out: ...)`), and then by what the wait saw; the processor
time covers that ask alone and is left out when the ask was refused at once. When the process had ended, the
clause is only `the application had stopped answering /locate (when the ask ran out: its process had ended
...)`.
The `win32`, `wpf`, `winforms` and `uia` adapters can answer while that thread is busy, so the runner asks the application's
window too. Its silence means the same, a busy UI thread, and has words of its own: `the application answered /locate, but
its window took no message within ...` at a case's start, `the application answered /locate, but its window took no message,
so its main thread was busy with, or hung by, the work before this line` in the middle of a case.
Measured on a consuming project's desktop: the case failed while a remote desktop client had the foreground
and 0.6 GB of 7 GB was free, and passed in the next run of the suite.

Fix: read silence as "the application was busy", not as a wrong locator or a stale catalogue entry. When the
facts say another program had the foreground or memory was low, and (on a toolkit the mark covers) Windows marks
no window of the application, look at the machine first: who else worked on that desktop, what ran beside the
suite. Otherwise look at what the previous step started; the wait and the count of asks in the message tell you whether the
budget was the problem. Do not add a sleep or a `pause` to the case to hide it (`pause` is for an application timer nothing on
screen shows, not for a busy thread): report it with the step that preceded the silence.
