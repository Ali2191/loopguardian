"""Decides when a session is going round in circles.

A detector follows one session. Feed it records in order; it returns an alert
the moment a loop is found, and stays quiet until that loop is broken and a
new one starts, so one problem gives one alert.
"""

from __future__ import annotations

import json
import re
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from .config import Detection
from .parser import Record, ToolCall, ToolResult

# Tools that change files. A successful call to one of them is progress.
EDIT_TOOLS = {"Edit", "MultiEdit", "Write", "NotebookEdit"}

# Longest repeating pattern to look for: A A A, A B A B, or A B C A B C.
MAX_CYCLE = 3

# Stagnation needs this many calls in the window before it is worth judging.
MIN_CALLS_FOR_STAGNATION = 10


@dataclass(frozen=True)
class Alert:
    kind: str  # "tool_loop", "error_loop" or "stagnation"
    session: str
    project: str
    message: str
    advice: str
    time: datetime
    count: int

    def as_dict(self) -> dict:
        data = asdict(self)
        data["time"] = self.time.isoformat()
        return data


def fingerprint(call: ToolCall) -> str:
    """Two calls are the same when the tool and every argument match."""
    # "description" is the agent's own caption and changes between identical calls.
    arguments = {key: value for key, value in call.input.items() if key != "description"}
    return call.name + json.dumps(arguments, sort_keys=True, default=str)


_NOISE = [
    (re.compile(r"\x1b\[[0-9;]*m"), ""),  # terminal colours
    (re.compile(r"0x[0-9a-fA-F]+"), "0x"),  # memory addresses
    (re.compile(r"\b\d+(\.\d+)?\s?(ms|s|seconds?)\b"), "TIME"),
    (re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}\S*"), "TIME"),
    (re.compile(r"\s+"), " "),
]


def normalise_error(text: str) -> str:
    """Drops the parts of an error that change from one run to the next."""
    for pattern, replacement in _NOISE:
        text = pattern.sub(replacement, text)
    return text.strip()[:2000]


def _describe(call: ToolCall) -> str:
    for key in ("file_path", "path", "command", "pattern", "url", "query"):
        value = call.input.get(key)
        if isinstance(value, str) and value:
            value = " ".join(value.split())
            return f"{call.name} ({value[:60]}{'...' if len(value) > 60 else ''})"
    return call.name


class SessionDetector:
    def __init__(self, session: str, settings: Detection, project: str = ""):
        self.session = session
        self.project = project
        self.settings = settings
        self.total_calls = 0
        self.total_errors = 0
        self.total_edits = 0
        self._calls: deque[tuple[str, ToolCall]] = deque(maxlen=200)
        self._errors: deque[str] = deque(maxlen=20)
        self._pending: dict[str, ToolCall] = {}
        self._last_edit: datetime | None = None
        self._started: datetime | None = None
        self._active: set[str] = set()

    def feed(self, record: Record) -> list[Alert]:
        if record.cwd and not self.project:
            self.project = record.cwd
        alerts: list[Alert | None] = []
        for call in record.calls:
            self._started = self._started or call.time
            self.total_calls += 1
            self._calls.append((fingerprint(call), call))
            self._pending[call.id] = call
            alerts.append(self._tool_loop(call))
            alerts.append(self._stagnation(call.time))
        for result in record.results:
            alerts.append(self._result(result))
        return [alert for alert in alerts if alert]

    # -- results: progress and errors -------------------------------------

    def _result(self, result: ToolResult) -> Alert | None:
        call = self._pending.pop(result.call_id, None)
        if not result.is_error:
            if call and call.name in EDIT_TOOLS:
                self.total_edits += 1
                self._last_edit = result.time
                self._active.discard("stagnation")
            return None

        self.total_errors += 1
        error = normalise_error(result.text)
        if self._errors and self._errors[-1] != error:
            self._active.discard("error_loop")
        self._errors.append(error)

        needed = self.settings.error_repeats
        count = self._errors.count(error)
        if not error or count < needed or "error_loop" in self._active:
            return None
        self._active.add("error_loop")
        first_line = result.text.strip().splitlines()[0][:120]
        return self._alert(
            "error_loop",
            f"The same error came back {count} times: {first_line}",
            "Stop the agent, read the error yourself and tell it the cause.",
            result.time,
            count,
        )

    # -- repeated calls ----------------------------------------------------

    def _tool_loop(self, call: ToolCall) -> Alert | None:
        cycle = self._cycle()
        if cycle is None:
            self._active.discard("tool_loop")
            return None
        if "tool_loop" in self._active:
            return None
        self._active.add("tool_loop")
        repeats = self.settings.tool_call_repeats
        steps = [_describe(item) for _, item in list(self._calls)[-cycle:]]
        if cycle == 1:
            message = f"{steps[0]} ran {repeats} times in a row with the same input"
        else:
            message = f"The same {cycle} steps ran {repeats} times: " + ", then ".join(steps)
        return self._alert(
            "tool_loop",
            message,
            "Interrupt it and give more context, or ask it to try another way.",
            call.time,
            repeats,
        )

    def _cycle(self) -> int | None:
        """Length of the repeating pattern that the latest calls form, if any."""
        repeats = self.settings.tool_call_repeats
        prints = [item[0] for item in self._calls]
        for length in range(1, MAX_CYCLE + 1):
            size = length * repeats
            if len(prints) < size:
                break
            tail = prints[-size:]
            if tail == tail[:length] * repeats:
                return length
        return None

    # -- busy without getting anywhere --------------------------------------

    def _stagnation(self, now: datetime) -> Alert | None:
        """Many calls, no file changed, and most of the calls are repeats.

        The last condition keeps honest research quiet: reading 30 different
        files changes nothing either, but it is not a loop.
        """
        minutes = self.settings.stagnation_minutes
        window = timedelta(minutes=minutes)
        since = self._last_edit or self._started
        if since is None or now - since < window:
            return None
        recent = [print_ for print_, call in self._calls if now - call.time <= window]
        if len(recent) < MIN_CALLS_FOR_STAGNATION or len(set(recent)) > len(recent) / 2:
            self._active.discard("stagnation")
            return None
        if "stagnation" in self._active:
            return None
        self._active.add("stagnation")
        return self._alert(
            "stagnation",
            f"{len(recent)} tool calls in {minutes} minutes, mostly repeats, and no file changed",
            "Check what it is trying to do. A smaller, clearer task often helps.",
            now,
            len(recent),
        )

    def _alert(self, kind: str, message: str, advice: str, time: datetime, count: int) -> Alert:
        return Alert(kind, self.session, self.project, message, advice, time, count)
