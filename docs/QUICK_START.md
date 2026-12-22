# Quick start

LoopGuardian watches the logs Claude Code writes on your machine and warns you when a session looks stuck. It is a prototype: see the [status section of the README](../README.md#status) first.

## 1. Install

```sh
pip install loopguardian
brew install terminal-notifier   # macOS desktop alerts
```

## 2. Set it up

```sh
loopguardian setup
loopguardian validate
```

`setup` asks how sensitive detection should be and writes `~/.loopguard/config.json`.

## 3. Start watching

```sh
loopguardian start
```

Leave it running in its own terminal and use Claude Code as usual. Ctrl+C stops it.

## 4. Check on it

```sh
loopguardian status
loopguardian analytics
```

If something does not work, see [Troubleshooting](TROUBLESHOOTING.md). Every setting is in the [User guide](USER_GUIDE.md).
