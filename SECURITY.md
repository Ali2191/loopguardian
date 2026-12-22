# Security policy

## Reporting a vulnerability

Please do not post the details of a vulnerability in a public issue.

If this repository's **Security** tab shows **Report a vulnerability**, use that: the report reaches only the maintainer. If it does not, open an issue that says you have a security report for LoopGuardian, without any details, and the maintainer will arrange a private way to send it.

A useful report says what you found, what an attacker gains, the commit you tested and the steps to reproduce it. LoopGuardian is kept by one person, so replies are best effort.

## Supported versions

The latest release on PyPI and the `main` branch.

## What counts

- session content (which can hold code and secrets) leaving the machine or being written somewhere others can read
- a log file that makes LoopGuardian run a command
