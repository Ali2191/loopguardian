# How it works

Claude Code writes each session to a file of JSON lines under `~/.claude/projects`. Two kinds of record matter: the agent's tool calls, and the results of those calls.

| File | Job |
|---|---|
| `parser.py` | Turns a log line into tool calls and results |
| `detector.py` | Follows one session and decides when it is looping |
| `watcher.py` | Reads what is new in every active log |
| `notify.py`, `service.py` | Notifications, and starting at login |
| `config.py`, `history.py` | Settings and past alerts |

## Repeated action

Two calls are the same when the tool and all arguments match. The caption the agent writes for a command is left out, because it changes while the command does not. The detector also finds two or three steps that repeat together, such as read, run, read, run.

## Repeated error

Only results that Claude Code marks as errors count. Before comparing, the detector removes timings, memory addresses and terminal colours, so the same failure matches from one run to the next. It looks at the last 20 errors.

## No progress

This alert needs all three: no successful edit for `stagnation_minutes`, at least 10 calls in that time, and at least half of them repeats.

## Starting in the middle

When the watcher starts, it reads the current logs to learn what has happened, but only reports loops from the last two minutes.
