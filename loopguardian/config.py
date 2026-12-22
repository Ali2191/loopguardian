"""Settings, read from JSON.

Looked up in this order: the path given with ``--config``, then
``loopguardian.config.json`` in the current folder, then
``~/.loopguardian/config.json``. Missing settings use the defaults below.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

LOCAL_NAME = "loopguardian.config.json"


class ConfigError(Exception):
    """The config file cannot be used. The message says what to change."""


def home() -> Path:
    """Where LoopGuardian keeps its own files."""
    return Path(os.environ.get("LOOPGUARDIAN_HOME", Path.home() / ".loopguardian"))


def claude_projects() -> Path:
    """Where Claude Code keeps its session logs."""
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(base) if base else Path.home() / ".claude") / "projects"


@dataclass
class Detection:
    tool_call_repeats: int = 3
    error_repeats: int = 3
    stagnation_minutes: int = 10


@dataclass
class Notifications:
    enabled: bool = True
    sound: bool = True
    throttle_seconds: int = 30


@dataclass
class Config:
    detection: Detection = field(default_factory=Detection)
    notifications: Notifications = field(default_factory=Notifications)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


# setting: (lowest, highest) accepted value
LIMITS = {
    "tool_call_repeats": (2, 20),
    "error_repeats": (2, 20),
    "stagnation_minutes": (1, 120),
    "throttle_seconds": (0, 3600),
}


def _section(cls: type, name: str, data: Any) -> Any:
    if not isinstance(data, dict):
        raise ConfigError(f'"{name}" must be a group of settings in {{ }}')
    known = {item.name: item.type for item in fields(cls)}
    for key, value in data.items():
        label = f"{name}.{key}"
        if key not in known:
            raise ConfigError(f'Unknown setting "{label}". Known: {", ".join(known)}')
        if key in LIMITS:
            low, high = LIMITS[key]
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ConfigError(f'"{label}" must be a whole number from {low} to {high}, not {value!r}')
        elif not isinstance(value, bool):
            raise ConfigError(f'"{label}" must be true or false, not {value!r}')
    return cls(**data)


def from_dict(data: Any) -> Config:
    if not isinstance(data, dict):
        raise ConfigError("The config file must contain a JSON object")
    for key in data:
        if key not in ("detection", "notifications"):
            raise ConfigError(f'Unknown section "{key}". Known: detection, notifications')
    return Config(
        detection=_section(Detection, "detection", data.get("detection", {})),
        notifications=_section(Notifications, "notifications", data.get("notifications", {})),
    )


def find(explicit: str | None = None) -> Path | None:
    if explicit:
        path = Path(explicit).expanduser()
        if not path.exists():
            raise ConfigError(f"No config file at {path}")
        return path
    for path in (Path.cwd() / LOCAL_NAME, home() / "config.json"):
        if path.exists():
            return path
    return None


def load(explicit: str | None = None) -> Config:
    path = find(explicit)
    if path is None:
        return Config()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ConfigError(f"{path} is not valid JSON: {error}") from error
    except OSError as error:
        raise ConfigError(f"Cannot read {path}: {error}") from error
    try:
        return from_dict(data)
    except ConfigError as error:
        raise ConfigError(f"{path}: {error}") from error


def save(config: Config, path: Path | None = None) -> Path:
    path = path or home() / "config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config.as_dict(), indent=2) + "\n", encoding="utf-8")
    return path
