---
agent_step: windows-shell
last_verified: 2026-10-16
---

# Windows ships Pester 3.4, which cannot run Pester 5 tests

The Pester module that comes with Windows is 3.4. A Pester 5 test file (`BeforeAll`, `-ForEach`, `Should -Be`)
fails under it with errors about the test syntax, not about the version.

Fix: install Pester 5 for the user or machine (`Install-Module Pester -MinimumVersion 5.5 -SkipPublisherCheck`)
and import it by version (`Import-Module Pester -MinimumVersion 5.0`) before you run the tests.
