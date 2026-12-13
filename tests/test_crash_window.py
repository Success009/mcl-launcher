import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcl_launcher import crash_window


def test_window_shows_the_whole_log_and_the_crash_report(tmp_path):
    log = tmp_path / "last-launch.log"
    log.write_text("first line\n" + "x\n" * 5000 + "last line\n", encoding="utf-8")
    (tmp_path / "crash-reports").mkdir()
    (tmp_path / "crash-reports" / "crash-1.txt").write_text("THE CRASH", encoding="utf-8")
    text = crash_window.render(str(log), str(tmp_path))
    assert "first line" in text and "last line" in text and "THE CRASH" in text


def test_missing_log_does_not_fail(tmp_path):
    assert "empty" in crash_window.render(str(tmp_path / "none.log"), "")


def test_work_dir_is_read_from_the_command():
    assert crash_window.work_dir_of(["py", "--work-dir", "w", "start", "v"]) == "w"
    assert crash_window.work_dir_of(None) == ""
