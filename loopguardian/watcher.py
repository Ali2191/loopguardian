"""Follows every active session log and reports new alerts."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import Config, claude_projects
from .detector import Alert, SessionDetector
from .parser import parse_lines

# Logs not written to for this long are not opened until they change again.
ACTIVE_WITHIN = 60 * 60

# When following starts mid-session, older loops are history, not news.
FRESH = timedelta(minutes=2)


@dataclass
class _Tail:
    detector: SessionDetector
    offset: int = 0
    partial: bytes = b""


def session_files(root: Path | None = None) -> Iterator[Path]:
    """All session logs, including those of subagents."""
    root = root or claude_projects()
    if root.is_dir():
        yield from root.rglob("*.jsonl")


class Watcher:
    def __init__(self, config: Config, on_alert: Callable[[Alert], None], root: Path | None = None):
        self.config = config
        self.on_alert = on_alert
        self.root = root or claude_projects()
        self.tails: dict[Path, _Tail] = {}

    def poll(self) -> int:
        """Reads what is new in every active log. Returns the lines read."""
        read = 0
        for path in session_files(self.root):
            try:
                stat = path.stat()
                tail = self.tails.get(path)
                if tail is None:
                    if time.time() - stat.st_mtime > ACTIVE_WITHIN:
                        continue
                    tail = self.tails[path] = self._new_tail(path)
                if stat.st_size < tail.offset:  # rewritten from the start
                    tail = self.tails[path] = self._new_tail(path)
                if stat.st_size > tail.offset:
                    read += self._read(path, tail)
            except OSError:  # deleted or locked between listing and reading
                self.tails.pop(path, None)
        return read

    def _new_tail(self, path: Path) -> _Tail:
        return _Tail(SessionDetector(path.stem, self.config.detection))

    def _read(self, path: Path, tail: _Tail) -> int:
        with open(path, "rb") as handle:
            handle.seek(tail.offset)
            data = tail.partial + handle.read()
            tail.offset = handle.tell()
        # Claude Code may be halfway through a line: keep the rest for later.
        *lines, tail.partial = data.split(b"\n")
        oldest = datetime.now(timezone.utc) - FRESH
        for record in parse_lines(line.decode("utf-8", "replace") for line in lines):
            for alert in tail.detector.feed(record):
                if alert.time >= oldest:
                    self.on_alert(alert)
        return len(lines)

    def run(self, interval: float = 2.0) -> None:
        while True:
            self.poll()
            time.sleep(interval)
