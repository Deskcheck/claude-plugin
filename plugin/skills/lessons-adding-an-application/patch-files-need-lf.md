---
agent_step: adding-an-application
last_verified: 2026-10-17
---

# Keep a test project's `.patch` files at LF line endings

A build script that applies a `.patch` to the application's clone failed on a fresh clone made with
`core.autocrlf=true`: git checked the patch out with CRLF endings and `git apply` no longer matched it.

Add this line to the test project's `.gitattributes` before the first patch is committed:

```text
*.patch text eol=lf
```

Then prove it on a fresh clone with the other line-ending setting, not on the working copy that wrote it.
