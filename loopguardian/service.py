"""Starts the watcher at login: launchd on macOS, systemd on Linux."""

from __future__ import annotations

import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

from .config import home

LABEL = "dev.loopguardian.watcher"


class ServiceError(Exception):
    pass


def _command() -> list[str]:
    return [sys.executable, "-m", "loopguardian", "start"]


def location() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
    return Path.home() / ".config" / "systemd" / "user" / "loopguardian.service"


def definition() -> bytes:
    log = str(home() / "watcher.log")
    if sys.platform == "darwin":
        return plistlib.dumps(
            {
                "Label": LABEL,
                "ProgramArguments": _command(),
                "RunAtLoad": True,
                "KeepAlive": {"SuccessfulExit": False},
                "StandardOutPath": log,
                "StandardErrorPath": log,
            }
        )
    command = " ".join(f'"{part}"' for part in _command())
    return (
        "[Unit]\nDescription=LoopGuardian: watches Claude Code for loops\n\n"
        f"[Service]\nExecStart={command}\nRestart=on-failure\n\n"
        "[Install]\nWantedBy=default.target\n"
    ).encode()


def _run(*arguments: str, check: bool = True) -> None:
    result = subprocess.run(arguments, check=False, capture_output=True, text=True)
    if check and result.returncode:
        raise ServiceError((result.stderr or result.stdout).strip() or f"{arguments[0]} failed")


def _require() -> None:
    tool = "launchctl" if sys.platform == "darwin" else "systemctl"
    if not shutil.which(tool):
        raise ServiceError(f"{tool} was not found. Run `loopguardian start` yourself instead.")


def install() -> Path:
    _require()
    path = location()
    path.parent.mkdir(parents=True, exist_ok=True)
    home().mkdir(parents=True, exist_ok=True)
    path.write_bytes(definition())
    if sys.platform == "darwin":
        _run("launchctl", "unload", str(path), check=False)
        _run("launchctl", "load", "-w", str(path))
    else:
        _run("systemctl", "--user", "daemon-reload")
        _run("systemctl", "--user", "enable", "--now", "loopguardian.service")
    return path


def uninstall() -> bool:
    """Returns False when it was not installed."""
    path = location()
    if not path.exists():
        return False
    _require()
    if sys.platform == "darwin":
        _run("launchctl", "unload", "-w", str(path), check=False)
    else:
        _run("systemctl", "--user", "disable", "--now", "loopguardian.service", check=False)
    path.unlink()
    return True


def installed() -> bool:
    return location().exists()
