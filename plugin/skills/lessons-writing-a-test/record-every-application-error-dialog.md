---
agent_step: writing-a-test
last_verified: 2026-09-27
---

# Record every application-error dialog you meet while writing a test

An error dialog met while authoring is a finding about the product even when it looks minor - a
date-parse error rather than an access violation - because in production it tells a user to restart the
application. It is easy to dismiss and move on, and then nobody knows it exists.

Fix: note each one - what you did, the dialog's text or picture, the build - where the project's notes say
findings go, and tell the developer. Never write the test around it silently: no `interruptions` entry and
no `if-present` line that hides it.
