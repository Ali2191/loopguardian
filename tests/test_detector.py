import pytest

from loopguardian.config import Detection
from loopguardian.detector import SessionDetector, normalise_error
from loopguardian.parser import parse_line, read_session


def alerts(log, **settings):
    detector = SessionDetector("s", Detection(**settings))
    return [alert for record in read_session(log.path) for alert in detector.feed(record)]


def kinds(log, **settings):
    return [alert.kind for alert in alerts(log, **settings)]


def test_same_call_three_times(log):
    for _ in range(3):
        log.call("Bash", command="npm test")
    found = alerts(log)
    assert [alert.kind for alert in found] == ["tool_loop"]
    assert "Bash (npm test) ran 3 times" in found[0].message
    assert found[0].project == "/work/shop"


def test_two_times_is_not_a_loop(log):
    log.call("Bash", command="npm test").call("Bash", command="npm test")
    assert kinds(log) == []


def test_different_input_is_not_a_loop(log):
    for number in range(10):
        log.call("Read", file_path=f"/work/{number}.py")
    assert kinds(log) == []


def test_changed_caption_is_still_the_same_call(log):
    for caption in ("Run tests", "Run the tests again", "Try tests once more"):
        log.call("Bash", command="npm test", description=caption)
    assert kinds(log) == ["tool_loop"]


def test_steps_that_repeat_together(log):
    for _ in range(3):
        log.call("Read", file_path="/a.py").call("Bash", command="pytest")
    found = alerts(log)
    assert [alert.kind for alert in found] == ["tool_loop"]
    assert "same 2 steps" in found[0].message


def test_test_edit_test_is_normal_work(log):
    for number in range(6):
        log.call("Bash", command="pytest").call("Edit", file_path="/a.py", new_string=str(number))
    assert kinds(log) == []


def test_one_alert_per_loop_and_a_new_one_after_it_breaks(log):
    for _ in range(8):
        log.call("Bash", command="npm test")
    assert kinds(log) == ["tool_loop"]
    log.call("Read", file_path="/a.py")
    for _ in range(3):
        log.call("Bash", command="npm test")
    assert kinds(log) == ["tool_loop", "tool_loop"]


def test_same_error_from_different_commands(log):
    for number in range(3):
        log.call("Bash", "Error: Cannot find module 'react'", error=True, command=f"node try{number}.js")
    found = alerts(log)
    assert [alert.kind for alert in found] == ["error_loop"]
    assert "Cannot find module 'react'" in found[0].message


def test_different_errors_are_not_a_loop(log):
    for number in range(5):
        log.call("Bash", f"Error in file{number}.js", error=True, command=f"node {number}")
    assert kinds(log) == []


def test_the_word_error_in_normal_output_is_not_an_error(log):
    for number in range(5):
        log.call("Read", "def handle_error(): ...", file_path=f"/{number}.py")
    assert kinds(log) == []


def test_errors_match_when_only_timings_differ():
    assert normalise_error("failed after 1.2s at 0x7f3a") == normalise_error("failed  after 9.8s at 0x11ff")


def test_stagnation(log):
    for _ in range(12):
        for path in ("/a.py", "/b.py", "/c.py", "/d.py"):
            log.call("Read", file_path=path).wait(seconds=20)
    assert "stagnation" in kinds(log, tool_call_repeats=20)


def test_research_is_not_stagnation(log):
    for number in range(60):
        log.call("Read", file_path=f"/{number}.py").wait(seconds=20)
    assert kinds(log) == []


def test_edits_reset_stagnation(log):
    for number in range(60):
        log.call("Read", file_path=f"/{number % 4}.py").wait(seconds=20)
        if number % 10 == 0:
            log.call("Edit", file_path="/x.py", new_string=str(number))
    assert "stagnation" not in kinds(log, tool_call_repeats=20)


def test_a_failed_edit_is_not_progress(log):
    for number in range(60):
        log.call("Read", file_path=f"/{number % 4}.py").wait(seconds=20)
        if number % 10 == 0:
            log.call("Edit", f"no match {number}", error=True, file_path="/x.py", new_string=str(number))
    assert "stagnation" in kinds(log, tool_call_repeats=20)


@pytest.mark.parametrize("line", [
    "", "not json", "[]", "{}", '{"message": "text"}', '{"message": {"content": "hello"}}',
    '{"message": {"content": [1, null, {"type": "text"}]}}', '{"type": "summary", "summary": "x"}',
])
def test_lines_without_tool_activity_are_skipped(line):
    assert parse_line(line) is None


def test_result_content_as_plain_string():
    line = ('{"message": {"content": [{"type": "tool_result", "tool_use_id": "1", '
            '"is_error": true, "content": "boom"}]}}')
    assert parse_line(line).results[0].text == "boom"
