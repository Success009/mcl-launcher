import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcl_launcher import config, reporter


def test_report_holds_everything_needed_to_solve_the_crash(tmp_path, monkeypatch):
    monkeypatch.setattr(reporter, "get_config_dir", lambda: str(tmp_path / "config"))
    monkeypatch.setattr(config, "load_settings", lambda: {"ram_allocation": "4G", "jvm_args": "-XX:+UseG1GC"})
    work = tmp_path / "work"
    for folder in ("crash-reports", "logs", "mods"):
        (work / folder).mkdir(parents=True)
    (work / "crash-reports" / "crash-1.txt").write_text("---- Minecraft Crash Report ----\nTHE CRASH")
    (work / "hs_err_pid1.log").write_text(
        "# Problematic frame:\n# C  [atio6axx.dll+0x1234]\n\n"
        "Environment Variables:\nSECRET_KEY=hunter2\nPATH=x\n\n"
        "Other section\n")
    (work / "logs" / "latest.log").write_text("HEAD-LINE\nsecond\n")
    (work / "logs" / "debug.log").write_text("DEBUG-DETAIL\n")
    (work / "mods" / "coolmod-1.0.jar").write_text("x")
    cmd = ["python", "--work-dir", str(work), "start", "forge:1.20.1"]
    title, body, fp = reporter.build_report("game crash", "forge:1.20.1", 1, cmd)
    for wanted in ("THE CRASH", "atio6axx.dll", "HEAD-LINE", "DEBUG-DETAIL", "coolmod-1.0.jar",
                   "RAM 4G", "-XX:+UseG1GC", "Other section"):
        assert wanted in body, wanted
    assert "hunter2" not in body


def test_a_comment_carries_the_whole_report(monkeypatch):
    calls = []

    def fake(method, url, token=None, data=None, timeout=8):
        calls.append((method, url, data))
        if "search/issues" in url:
            return {"items": [{"state": "open", "title": "[auto] x [abc123]", "number": 7, "html_url": "u"}]}
        return {}

    monkeypatch.setattr(reporter, "_request", fake)
    monkeypatch.setattr(reporter, "_token", lambda: "t")
    reporter.submit("t", "A" * 30000, "abc123")
    assert len(calls[-1][2]["body"]) > 30000
