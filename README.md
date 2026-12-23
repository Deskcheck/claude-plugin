# Deskcheck

Deskcheck lets AI coding agents verify changes in real Windows desktop GUIs, backed by a deterministic runner and
real OS input. It is for developers of Windows desktop applications, legacy ones included: Delphi, WinForms, WPF,
Win32, Qt, Python, Java and Electron. The runner starts the application, clicks and types with the real mouse and
keyboard, reads back what the windows show, writes a plain verdict (`Result: PASSED` or `Result: FAILED`) and returns
an exit code any agent or CI reads.

This repository holds the Deskcheck Claude Code plugin and its marketplace, the install and command-line guides, and
the [releases](https://github.com/Deskcheck/claude-plugin/releases). Website: [deskcheck.pro](https://deskcheck.pro).

## Install

With [Claude Code](https://claude.com/claude-code), on Windows x64 with Windows PowerShell 5.1 and git:

1. Get a license key: sign up at https://account.deskcheck.pro/signup for the free Community License; the key comes
   by email. Setup asks you to enter it before the first run.
2. `/plugin marketplace add Deskcheck/claude-plugin`
3. `/plugin install deskcheck@deskcheck`
4. `/deskcheck:setup` in your project.

Setup installs the Deskcheck release archive, finds your application's technology, wires its adapter into a test
build and runs a first case. A session that was already running needs `/reload-plugins` (or a restart) before
`/deskcheck:setup`. Every way to install, the release archive by hand included: [docs/install.md](docs/install.md);
the runner's commands: [docs/cli.md](docs/cli.md).

## License

Deskcheck is proprietary software under the Deskcheck Developer Tools License: see [LICENSE](LICENSE) and the
[subscription terms](docs/subscription-terms.md). A free Community License for one named person: sign up at
https://account.deskcheck.pro/signup. Licenses for approved open-source projects and for beta testers, and purchase,
are on request. Write to
hello@deskcheck.pro or use the contact on [deskcheck.pro](https://deskcheck.pro).
