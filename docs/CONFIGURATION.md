# Configuration

LoopGuardian uses the first config file it finds:

1. the one given with `loopguardian --config PATH`
2. `loopguardian.config.json` in the current folder
3. `~/.loopguardian/config.json`

Leave a setting out to use its default. Run `loopguardian validate` after a change, and restart the watcher.

| Setting | Default | Range | Meaning |
|---|---|---|---|
| `detection.tool_call_repeats` | 3 | 2 to 20 | How often the same step must repeat |
| `detection.error_repeats` | 3 | 2 to 20 | How often the same error must come back |
| `detection.stagnation_minutes` | 10 | 1 to 120 | How long it may be busy without changing a file |
| `notifications.enabled` | true | | Desktop notifications. Alerts always appear in the terminal and in `history` |
| `notifications.sound` | true | | Sound with each notification (macOS) |
| `notifications.throttle_seconds` | 30 | 0 to 3600 | Shortest time between two notifications for one session |

## Environment variables

| Variable | Meaning |
|---|---|
| `CLAUDE_CONFIG_DIR` | Claude Code's own setting for its folder. LoopGuardian follows it |
| `LOOPGUARDIAN_HOME` | Where LoopGuardian keeps its config and history. Default `~/.loopguardian` |

## Notifications

macOS uses its built-in notifications, or `terminal-notifier` if you have it. Linux uses `notify-send`. Try yours with `loopguardian test-notification`. On macOS, allow notifications for Script Editor in System Settings if nothing appears.
