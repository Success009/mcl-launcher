import gzip
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcl_launcher import logs, reporter


def _file(path, text, stamp):
    path.parent.mkdir(parents=True, exist_ok=True)
    opener = gzip.open if path.name.endswith(".gz") else open
    with opener(str(path), "wt", encoding="utf-8") as f:
        f.write(text)
    os.utime(str(path), (stamp, stamp))


def _setup(tmp_path, monkeypatch):
    mc = tmp_path / "mc"
    now = 1_800_000_000
    a = mc / "instances" / "fabric_1.21"
    _file(a / "logs" / "2026-01-01-1.log.gz", "oldest", now - 9_000_000)
    _file(a / "logs" / "latest.log", "newest Session ID is token:abc:def)", now)
    _file(mc / "logs" / "latest.log", "middle", now - 500_000)
    _file(a / "crash-reports" / "crash-x-client.txt", "THE CRASH", now + 5)
    monkeypatch.delenv("MCL_NO_REPORT", raising=False)
    monkeypatch.setattr(logs, "get_minecraft_dir", lambda: str(mc))
    monkeypatch.setattr(reporter, "get_config_dir", lambda: str(tmp_path / "config"))
    sent = []

    def submit(title, body, fp, comment=True):
        sent.append(body)
        return "url"

    monkeypatch.setattr(reporter, "submit", submit)
    return sent


def test_numbers_count_back_from_the_latest_log(tmp_path, monkeypatch):
    sent = _setup(tmp_path, monkeypatch)
    assert [logs.run(n) for n in (1, 2, 3)] == [0, 0, 0]
    assert "newest" in sent[0] and "THE CRASH" in sent[0] and "abc:def" not in sent[0]
    assert "middle" in sent[1] and "THE CRASH" not in sent[1]
    assert "oldest" in sent[2]


def test_a_number_that_does_not_exist_sends_nothing(tmp_path, monkeypatch, capsys):
    sent = _setup(tmp_path, monkeypatch)
    assert logs.run(99) == 1 and logs.run(0) == 1
    assert sent == [] and "does not exist" in capsys.readouterr().out


def test_failed_send_keeps_a_local_copy(tmp_path, monkeypatch, capsys):
    _setup(tmp_path, monkeypatch)

    def fail(*args, **kwargs):
        raise OSError("offline")

    monkeypatch.setattr(reporter, "submit", fail)
    assert logs.run(1) == 1
    assert "A copy is saved at" in capsys.readouterr().out
