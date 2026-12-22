import json
import os
import signal
import subprocess
import sys
import time

import pytest
from click.testing import CliRunner

from loopguardian import cli, config, notify, service


def run(*arguments, **options):
    return CliRunner().invoke(cli.cli, list(arguments), **options)


def test_every_command_has_help():
    for name in cli.cli.commands:
        assert run(name, "--help").exit_code == 0


def test_check_finds_a_loop_in_the_latest_session(log):
    for _ in range(3):
        log.call("Bash", command="npm test")
    result = run("check")
    assert result.exit_code == 0 and "Repeated action" in result.output
    assert json.loads(run("check", str(log.path), "--json").output)[0]["kind"] == "tool_loop"


def test_check_without_sessions_or_loops(log):
    assert run("check").exit_code == 1
    log.call("Read", file_path="/a")
    assert "No loops found" in run("check").output


def test_analytics(log):
    log.call("Edit", file_path="/a").call("Bash", "boom", error=True, command="x")
    row = run("analytics").output.splitlines()[1].split()
    assert row == ["session-1", "2", "1", "1", "0"]


def test_status():
    output = run("status").output
    assert "not running" in output and "defaults" in output


@pytest.mark.parametrize("content, message", [
    ("{", "not valid JSON"),
    ('{"detection": {"tool_call_repeats": "3"}}', "whole number from 2 to 20"),
    ('{"detection": {"tool_call_repeats": 1}}', "whole number from 2 to 20"),
    ('{"detection": {"speed": 3}}', "Unknown setting"),
    ('{"notifications": {"enabled": "yes"}}', "true or false"),
    ('{"other": {}}', "Unknown section"),
])
def test_validate_explains_a_bad_config(folders, content, message):
    (folders / config.LOCAL_NAME).write_text(content)
    result = run("validate")
    assert result.exit_code == 1 and message in result.output


def test_setup_writes_a_valid_config(monkeypatch):
    monkeypatch.setattr(notify, "send", lambda *_: True)
    result = run("setup", input="early\ny\nn\n")
    assert result.exit_code == 0, result.output
    loaded = config.load()
    assert loaded.detection.tool_call_repeats == 2
    assert loaded.notifications.sound is False


def test_three_wrong_alerts_make_it_less_sensitive(log):
    from loopguardian import history
    from loopguardian.detector import SessionDetector
    from loopguardian.parser import read_session

    for _ in range(3):
        log.call("Bash", command="x")
    detector = SessionDetector("s", config.Detection())
    alert = next(item for record in read_session(log.path) for item in detector.feed(record))
    for _ in range(3):
        history.add(alert)
    assert run("feedback", "1", "--wrong").exit_code == 0
    run("feedback", "2", "--wrong")
    assert "is now 4" in run("feedback", "#3", "--wrong").output
    assert config.load().detection.tool_call_repeats == 4
    assert "(wrong)" in run("history").output
    assert run("feedback", "99", "--right").exit_code == 1


def test_notification_text_cannot_break_out_of_the_script(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(notify.shutil, "which", lambda _: None)
    script = notify.command("T", 'x" & do shell script "id')[2]
    assert 'x\\" & do shell script \\"id' in script


def test_service_definition_runs_this_python():
    text = service.definition().decode()
    assert sys.executable in text and "loopguardian" in text


def test_start_reports_a_live_loop_and_stops_cleanly(log, folders):
    """The real program, watching a real file."""
    process = subprocess.Popen(
        [sys.executable, "-u", "-m", "loopguardian", "start"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=os.environ.copy(),
    )
    try:
        assert "Watching" in process.stdout.readline()
        assert "already running" in run("start").output
        for _ in range(3):
            log.call("Bash", command="npm test")
        time.sleep(3)
    finally:
        process.send_signal(signal.SIGINT)
    output, _ = process.communicate(timeout=10)
    assert "Repeated action #1" in output and "Stopped." in output
    assert process.returncode == 0
    assert cli.running_pid() is None
