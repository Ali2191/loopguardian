# Changelog

## 0.2.0

Rewritten around the log format that Claude Code uses.

- Finds sessions directly in the project folder, and subagent sessions.
- Reads new log lines as they are written.
- Detects two or three steps that repeat together.
- Counts only results marked as errors, and matches errors that differ in timings.
- Uses the system's own notifications. `terminal-notifier` is optional.
- New commands: `check`, `history`, `test-notification`, `service install`.
- Removed `performance`, `export` and `adapt`. `history --json` and `feedback` cover their use.
- The config moved to `~/.loopguardian/config.json`, and the Python package is now called `loopguardian`.
- Needs Python 3.10 or newer.

## 0.1.0

First release.
