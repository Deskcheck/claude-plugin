---
agent_step: adding-an-application
last_verified: 2026-10-30
---

# Build the application from a clean clone at a fixed tag, into a git-ignored folder of the test project

A release download cannot carry an in-app adapter, and a build from whatever the clone holds today cannot be
reproduced. A clone with local edits builds an application nobody else can rebuild, and a build placed
outside the test project never reaches the lane: the fleet's push takes only paths inside the project (no
absolute path, no `..`).

The project's build script takes the clone's path as a parameter (no machine path in the script), checks
that the clone is at the expected tag, refuses a clone with local changes, builds the way the application's
own CI does, and copies the output to a git-ignored `app/` folder inside the test project. A step that undoes
a patch throws when it fails, so the clone is never left half-patched.

One case needs no clone: an adapter that comes in through the launch rather than through the build. The Java
adapter starts from the application's start line (a launcher main put before the application's own main class), so
the application's released jar is exactly what its users run, and a pinned release download is enough. The build
script downloads it by its exact URL, refuses it unless its SHA-256 is the one recorded in the script, and copies it
to `app/` beside the adapter. The download is reproducible through the pin and the hash, which is what the clean
tagged clone gives a source build.
