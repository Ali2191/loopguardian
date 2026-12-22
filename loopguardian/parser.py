"""Reads the JSONL session logs that Claude Code writes.

One line is one record. The records that matter here:

* ``assistant`` records, whose message content holds ``tool_use`` blocks
* ``user`` records, whose message content holds ``tool_result`` blocks

Everything else (summaries, attachments, progress) is ignored, and so is any
line that cannot be read: a log format change must never crash the watcher.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]
    time: datetime


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    is_error: bool
    text: str
    time: datetime


@dataclass
class Record:
    calls: list[ToolCall] = field(default_factory=list)
    results: list[ToolResult] = field(default_factory=list)
    cwd: str = ""


def _time(value: Any) -> datetime:
    if isinstance(value, str) and value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def _text(content: Any) -> str:
    """A tool result's content is a string or a list of blocks."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            block["text"]
            for block in content
            if isinstance(block, dict) and isinstance(block.get("text"), str)
        )
    return ""


def parse_line(line: str) -> Record | None:
    """Returns the tool activity on one log line, or None if it has none."""
    try:
        data = json.loads(line)
    except ValueError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("message"), dict):
        return None
    content = data["message"].get("content")
    if not isinstance(content, list):
        return None

    time = _time(data.get("timestamp"))
    record = Record(cwd=data.get("cwd") if isinstance(data.get("cwd"), str) else "")
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "tool_use" and block.get("name"):
            arguments = block.get("input")
            record.calls.append(
                ToolCall(
                    id=str(block.get("id", "")),
                    name=str(block["name"]),
                    input=arguments if isinstance(arguments, dict) else {},
                    time=time,
                )
            )
        elif block.get("type") == "tool_result":
            record.results.append(
                ToolResult(
                    call_id=str(block.get("tool_use_id", "")),
                    is_error=block.get("is_error") is True,
                    text=_text(block.get("content")),
                    time=time,
                )
            )
    return record if record.calls or record.results else None


def parse_lines(lines: Iterable[str]) -> Iterator[Record]:
    for line in lines:
        record = parse_line(line)
        if record:
            yield record


def read_session(path: Path) -> list[Record]:
    with open(path, encoding="utf-8", errors="replace") as handle:
        return list(parse_lines(handle))
