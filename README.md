# LoopGuardian

Watches Claude Code sessions and warns you when the agent is going round in circles.

[![PyPI](https://img.shields.io/pypi/v/loopguardian)](https://pypi.org/project/loopguardian/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Status: prototype](https://img.shields.io/badge/status-prototype-orange)

A coding agent can get stuck: the same edit again, the same error again, tokens burning the whole time. LoopGuardian reads the session logs that Claude Code writes on your machine and looks for three signs of a loop. Nothing leaves your computer.

> **This is a prototype.** It looks for logs in `~/.claude/projects/<project>/sessions/`. Files stored directly in the project folder are not picked up, and many of the project's own tests fail. Read [Status](#status) before relying on it.

## What it detects

| Sign | Default |
|---|---|
| The same tool call with the same input | 3 times |
| The same error | 2 times |
| Activity with no file changes | 5 minutes |

## Install

Python 3.8 or newer. Desktop alerts work on macOS, through `terminal-notifier`.

```sh
pip install loopguardian
brew install terminal-notifier
```

The PyPI package called `loopguard` is a different project by other people.

## Use it

```sh
loopguardian setup      # answer a few questions, write the config
loopguardian validate   # check the config
loopguardian start      # start watching; Ctrl+C stops it
```

| Command | What it does |
|---|---|
| `status` | Shows whether each part is working |
| `analytics` | Reports on past sessions |
| `performance` | Shows its own memory and CPU use |
| `export` | Saves performance data as JSON |
| `adapt` | Shows how the thresholds have adjusted |
| `feedback` | Marks an alert as right or wrong |

## Configuration

`loopguard.config.json` in the current folder, or `~/.loopguard/config.json`:

```json
{
  "detection": {
    "tool_call_repeats": 3,
    "error_repeats": 2,
    "stagnation_minutes": 5,
    "adaptive_mode": true
  },
  "notifications": {
    "enabled": true,
    "throttle_seconds": 30
  }
}
```

Every setting is described in the [user guide](docs/USER_GUIDE.md).

## How it works

```
Claude Code log file -> file_watcher -> log_parser -> loop_detector -> notifications
```

`process_monitor` finds running Claude Code processes, and `session_discovery` matches them to log files.

## Status

Last worked on in May 2026. What needs doing, most useful first:

1. Find session files in the project folder itself, not only in `sessions/`.
2. Repair the test suite. The loop detector's own tests fail, partly because they were written for an older interface.
3. Run it against real Claude Code sessions.

Help with any of these is welcome.

## Documentation

[Quick start](docs/QUICK_START.md) · [User guide](docs/USER_GUIDE.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

## License

[MIT](LICENSE)
