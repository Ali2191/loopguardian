import json
from datetime import datetime, timedelta, timezone

import pytest


class Log:
    """Writes a session log in the format Claude Code uses."""

    def __init__(self, path, start=None):
        self.path = path
        self.time = start or datetime.now(timezone.utc)
        self.count = 0
        path.parent.mkdir(parents=True, exist_ok=True)

    def _write(self, kind, blocks):
        record = {
            "type": kind,
            "sessionId": self.path.stem,
            "cwd": "/work/shop",
            "timestamp": self.time.isoformat().replace("+00:00", "Z"),
            "message": {"role": kind, "content": blocks},
        }
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")

    def wait(self, **time):
        self.time += timedelta(**time)
        return self

    def call(self, name, result="ok", error=False, **arguments):
        self.count += 1
        identifier = f"toolu_{self.count}"
        self._write("assistant", [{"type": "tool_use", "id": identifier, "name": name, "input": arguments}])
        self._write("user", [{"type": "tool_result", "tool_use_id": identifier,
                              "is_error": error, "content": [{"type": "text", "text": result}]}])
        return self


@pytest.fixture(autouse=True)
def folders(tmp_path, monkeypatch):
    """Keeps tests away from the real home folder."""
    monkeypatch.setenv("LOOPGUARDIAN_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def log(folders):
    return Log(folders / "claude" / "projects" / "-work-shop" / "session-1.jsonl")
