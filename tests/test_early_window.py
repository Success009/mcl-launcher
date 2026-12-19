import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcl_launcher.instance_manager import disable_forge_early_window


def _read(folder):
    with open(os.path.join(str(folder), "config", "fml.toml"), encoding="utf-8") as f:
        return f.read()


def test_creates_the_file_when_missing(tmp_path):
    disable_forge_early_window(str(tmp_path))
    assert "earlyWindowControl = false" in _read(tmp_path)


def test_turns_an_existing_setting_off_and_keeps_the_rest(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "fml.toml").write_text("maxThreads = -1\nearlyWindowControl = true\nversionCheck = true\n")
    disable_forge_early_window(str(tmp_path))
    text = _read(tmp_path)
    assert "earlyWindowControl = false" in text and "maxThreads = -1" in text and "versionCheck = true" in text


def test_adds_the_setting_when_the_file_lacks_it(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "fml.toml").write_text("maxThreads = -1\n")
    disable_forge_early_window(str(tmp_path))
    text = _read(tmp_path)
    assert "maxThreads = -1" in text and "earlyWindowControl = false" in text
