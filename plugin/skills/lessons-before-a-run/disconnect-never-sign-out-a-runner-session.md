---
agent_step: before-a-run
last_verified: 2026-09-26
---

# Leave an interactive runner's remote session by disconnecting, never by signing out

A CI runner that runs GUI tests as a user process lives in that user's interactive session, and the
session ends with a sign-out. Two ways it ends unseen: someone closes the remote desktop with "Sign out"
rather than disconnecting, or a group policy time limit for disconnected sessions signs the user out after
a disconnect. Measured: a limit of one minute signed the runner's user out 65 seconds after every remote
desktop disconnect, and the runner died mid `dotnet test` with exit `0x40010004`.

Before relying on such a runner, check the policy's time limit for disconnected sessions (Remote Desktop
Session Host, Session Time Limits) is "Never", and leave the session by closing the remote desktop window
(disconnect). A runner job that dies with `0x40010004` while nobody touched it points at this first.
