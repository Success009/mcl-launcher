import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcl_launcher import config, reporter


def test_scrub_removes_private_data():
    text = ("--accessToken, abc123secret --uuid 1f846eee988c54dda9b17740a3e6a216 "
            "C:\\Users\\ASUS\\AppData\\Roaming /home/success0/x ip 129.154.249.65 "
            "github_pat_FAKEFAKEFAKE")
    out = reporter.scrub(text)
    for secret in ("abc123secret", "1f846eee988c54dda9b17740a3e6a216", "ASUS", "success0",
                   "129.154.249.65", "github_pat_FAKE"):
        assert secret not in out


def test_scrub_removes_a_user_name_with_spaces(monkeypatch):
    monkeypatch.setattr(reporter.os.path, "expanduser", lambda p: "/home/John Smith")
    assert "Smith" not in reporter.scrub("C:\\Users\\John Smith\\AppData and John Smith")


def test_fingerprint_ignores_numbers_but_not_versions_of_the_problem():
    a = reporter.fingerprint("game crash", "forge:1.20.1", 1, "Error at line 12")
    b = reporter.fingerprint("game crash", "forge:1.20.1", 1, "Error at line 99")
    c = reporter.fingerprint("game crash", "fabric:1.21", 1, "Error at line 12")
    assert a == b and a != c


def _setup(tmp_path, monkeypatch, consent):
    monkeypatch.setattr(reporter, "get_config_dir", lambda: str(tmp_path))
    monkeypatch.setattr(config, "load_settings", lambda: {"report_consent": consent})
    monkeypatch.delenv("MCL_NO_REPORT", raising=False)
    sent = []
    monkeypatch.setattr(reporter, "submit", lambda t, b, f: sent.append((t, f)))
    return sent


def test_report_is_saved_locally_and_sent_when_allowed(tmp_path, monkeypatch):
    sent = _setup(tmp_path, monkeypatch, True)
    path = reporter.handle("game crash", "forge:1.20.1", 1, ["python", "start", "forge:1.20.1"])
    assert os.path.isfile(path)
    assert len(sent) == 1


def test_nothing_is_sent_without_consent(tmp_path, monkeypatch):
    sent = _setup(tmp_path, monkeypatch, False)
    path = reporter.handle("game crash", "forge:1.20.1", 1)
    assert os.path.isfile(path) and sent == []


def test_opt_out_variable_stops_sending(tmp_path, monkeypatch):
    sent = _setup(tmp_path, monkeypatch, True)
    monkeypatch.setenv("MCL_NO_REPORT", "1")
    reporter.handle("game crash", "x", 1)
    assert sent == []


def test_duplicate_crash_adds_a_comment(monkeypatch):
    calls = []

    def fake(method, url, token=None, data=None, timeout=8):
        calls.append((method, url))
        if "search/issues" in url:
            return {"items": [{"state": "open", "title": "[auto] x [abc123]", "number": 7, "html_url": "u"}]}
        return {}

    monkeypatch.setattr(reporter, "_request", fake)
    monkeypatch.setattr(reporter, "_token", lambda: "t")
    monkeypatch.setattr(reporter, "REPO", "o/r")
    assert reporter.submit("t", "body", "abc123") == "u"
    assert calls[-1] == ("POST", "https://api.github.com/repos/o/r/issues/7/comments")


def test_new_crash_creates_an_issue(monkeypatch):
    calls = []

    def fake(method, url, token=None, data=None, timeout=8):
        calls.append((method, url))
        if "search/issues" in url:
            return {"items": []}
        return {"html_url": "new"}

    monkeypatch.setattr(reporter, "_request", fake)
    monkeypatch.setattr(reporter, "_token", lambda: "t")
    monkeypatch.setattr(reporter, "REPO", "o/r")
    assert reporter.submit("t", "body", "abc123") == "new"
    assert calls[-1] == ("POST", "https://api.github.com/repos/o/r/issues")


def test_built_in_token_decrypts():
    token = reporter._token()
    assert token.startswith("github_pat_") and len(token) > 50
