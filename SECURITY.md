# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| The latest 0.1.x release | Yes |
| Anything older | No |

## Reporting a vulnerability

Please do not open a public issue for a vulnerability. Report it privately, in either of two ways:

- through GitHub's private vulnerability reporting: the **Report a vulnerability** button on the
  [Security tab](https://github.com/Deskcheck/claude-plugin/security) of the public repository Deskcheck/claude-plugin;
- by email to security@deskcheck.pro.

Say which version you use, what you found and how to reproduce it.
A fix ships in a new 0.1.x release, and the advisory is published with it.

## What is in scope

The runner, the adapters, the fleet module, the Claude Code plugin and the published release packages.
Keep in mind that a Deskcheck run drives the real mouse and keyboard of the machine it runs on. The
adapters that run inside your application (Delphi VCL and FMX, WinForms, WPF, Win32, Qt, Java, Python)
listen on loopback (127.0.0.1) only: put them into test builds of your application, never into the
build you ship.
