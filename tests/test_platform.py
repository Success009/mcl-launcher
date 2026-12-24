import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcl_launcher import config


def test_windows_and_linux_are_supported(monkeypatch):
    for name in ("win32", "linux"):
        monkeypatch.setattr(config.sys, "platform", name)
        assert config.is_supported_system()


def test_mac_is_refused_unless_testing(monkeypatch):
    monkeypatch.setattr(config.sys, "platform", "darwin")
    monkeypatch.delenv("MCL_ALLOW_MAC", raising=False)
    assert not config.is_supported_system()
    monkeypatch.setenv("MCL_ALLOW_MAC", "1")
    assert config.is_supported_system()
