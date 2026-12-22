"""Desktop notifications, using what the system already has."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys


def command(title: str, message: str, sound: bool = True) -> list[str] | None:
    """The command that shows a notification here, or None if there is none."""
    if sys.platform == "darwin":
        if shutil.which("terminal-notifier"):
            extra = ["-sound", "default"] if sound else []
            return ["terminal-notifier", "-title", title, "-message", message, *extra]
        # json.dumps gives a safely quoted AppleScript string.
        script = (
            f"display notification {json.dumps(message, ensure_ascii=False)} "
            f"with title {json.dumps(title, ensure_ascii=False)}"
        )
        return ["osascript", "-e", script + (' sound name "Submarine"' if sound else "")]
    if shutil.which("notify-send"):
        return ["notify-send", "--app-name=LoopGuardian", "--", title, message]
    return None


def send(title: str, message: str, sound: bool = True) -> bool:
    """Shows a notification. Returns False when the system could not."""
    arguments = command(title, message, sound)
    if arguments is None:
        return False
    try:
        return subprocess.run(arguments, check=False, capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
