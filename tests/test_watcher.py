from datetime import datetime, timedelta, timezone

from conftest import Log

from loopguardian.config import Config
from loopguardian.watcher import Watcher


def test_alerts_as_the_log_grows(log):
    found = []
    watcher = Watcher(Config(), found.append)
    log.call("Bash", command="make").call("Bash", command="make")
    watcher.poll()
    assert found == []
    log.call("Bash", command="make")
    watcher.poll()
    assert [alert.kind for alert in found] == ["tool_loop"]
    watcher.poll()
    assert len(found) == 1


def test_a_line_written_in_two_parts(log):
    found = []
    watcher = Watcher(Config(), found.append)
    for _ in range(3):
        log.call("Bash", command="make")
    whole = log.path.read_bytes()
    log.path.write_bytes(whole[:-400])
    watcher.poll()
    assert found == []
    with open(log.path, "ab") as handle:
        handle.write(whole[-400:])
    watcher.poll()
    assert len(found) == 1


def test_loops_from_before_it_started_are_not_news(folders):
    old = Log(folders / "claude" / "projects" / "p" / "old.jsonl",
              start=datetime.now(timezone.utc) - timedelta(minutes=30))
    for _ in range(3):
        old.call("Bash", command="make")
    found = []
    Watcher(Config(), found.append).poll()
    assert found == []


def test_subagent_logs_are_watched(folders):
    sub = Log(folders / "claude" / "projects" / "p" / "session-1" / "subagents" / "agent-1.jsonl")
    for _ in range(3):
        sub.call("Bash", command="make")
    found = []
    Watcher(Config(), found.append).poll()
    assert len(found) == 1


def test_sessions_do_not_mix(folders):
    first = Log(folders / "claude" / "projects" / "p" / "a.jsonl")
    second = Log(folders / "claude" / "projects" / "p" / "b.jsonl")
    first.call("Bash", command="make").call("Bash", command="make")
    second.call("Bash", command="make")
    found = []
    Watcher(Config(), found.append).poll()
    assert found == []


def test_rewritten_and_deleted_logs(log):
    watcher = Watcher(Config(), lambda alert: None)
    for number in range(5):
        log.call("Read", file_path=str(number))
    watcher.poll()
    log.path.write_text("")
    log.call("Read", file_path="x")
    assert watcher.poll() == 2
    log.path.unlink()
    assert watcher.poll() == 0


def test_no_claude_folder_yet():
    assert Watcher(Config(), lambda alert: None).poll() == 0
