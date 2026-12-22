"""The list of past alerts, one JSON object per line."""

from __future__ import annotations

import json
from pathlib import Path

from .config import home
from .detector import Alert


def path() -> Path:
    return home() / "alerts.jsonl"


def add(alert: Alert) -> str:
    """Stores an alert and returns the short id shown to the user."""
    entries = load()
    identifier = str(max((int(entry["id"]) for entry in entries), default=0) + 1)
    path().parent.mkdir(parents=True, exist_ok=True)
    with open(path(), "a", encoding="utf-8") as handle:
        handle.write(json.dumps({"id": identifier, **alert.as_dict()}) + "\n")
    return identifier


def load() -> list[dict]:
    if not path().exists():
        return []
    entries = []
    for line in path().read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
            int(entry["id"])
        except (ValueError, KeyError, TypeError):
            continue
        entries.append(entry)
    return entries


def mark(identifier: str, correct: bool) -> dict | None:
    """Records whether an alert was right. Returns it, or None if unknown."""
    entries = load()
    found = next((entry for entry in entries if entry["id"] == identifier), None)
    if found is None:
        return None
    found["correct"] = correct
    path().write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
    return found
