# LoopGuardian

Warns you when Claude Code is going round in circles, before it burns your tokens.

[![CI](https://github.com/Ali2191/loopguardian/actions/workflows/ci.yml/badge.svg)](https://github.com/Ali2191/loopguardian/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)

A coding agent can get stuck: the same command again, the same error again, while you are in another window. LoopGuardian follows the session logs that Claude Code writes on your computer and sends a desktop notification when it sees a loop. It makes no network requests, and your logs stay on your machine.

```text
Repeated action #1
  Bash (npm test) ran 3 times in a row with the same input
  Interrupt it and give more context, or ask it to try another way.
  session 5f0c1c6e  /Users/you/shop
```

## Install

Python 3.10 or newer, on macOS or Linux.

```sh
pip install git+https://github.com/Ali2191/loopguardian.git
```

## Use it

```sh
loopguardian start              # watch every session; Ctrl+C stops it
loopguardian service install    # or run it in the background, from every login
```

That is all it needs. To see it work on a session you already have:

```sh
loopguardian check              # looks for loops in your latest session
```

## What it catches

| Alert | Meaning | Default |
|---|---|---|
| Repeated action | The same tool call with the same input, or the same two or three steps, over and over | 3 times |
| Repeated error | The same error, even when different commands cause it | 3 times |
| No progress | Many calls, mostly repeats, and no file changed | 10 minutes |

Normal work stays quiet. Test, edit, test, edit is not a loop, and neither is reading fifty different files. One loop gives one alert.

## Commands

| Command | What it does |
|---|---|
| `start` | Watches all sessions, subagents included |
| `service install`, `service uninstall` | Starts it at login, or stops that |
| `check [LOG]` | Looks for loops in a finished session (`--json` for scripts) |
| `status` | Shows whether it is running and what it can see |
| `analytics` | Calls, errors, edits and loops of recent sessions |
| `history` | Lists past alerts |
| `feedback ID --right` or `--wrong` | Rates an alert. Three wrong ones of a kind make it less sensitive |
| `setup` | Asks a few questions and writes the config |
| `validate` | Checks the config and explains any mistake |
| `test-notification` | Sends a test notification |

## Settings

`loopguardian setup` writes `~/.loopguardian/config.json`. A `loopguardian.config.json` in the folder you start from wins over it.

```json
{
  "detection": {
    "tool_call_repeats": 3,
    "error_repeats": 3,
    "stagnation_minutes": 10
  },
  "notifications": {
    "enabled": true,
    "sound": true,
    "throttle_seconds": 30
  }
}
```

Each setting is explained in [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## How it works

Every two seconds LoopGuardian reads what is new in the logs under `~/.claude/projects`. It compares each tool call with the ones before it and matches results to the calls that caused them, so it knows a real error from a file that contains the word "error". The details are in [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md).

## Development

```sh
git clone https://github.com/Ali2191/loopguardian.git
cd loopguardian
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [changelog](CHANGELOG.md).

## License

[MIT](LICENSE)
