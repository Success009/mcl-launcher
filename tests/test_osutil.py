import io
import os
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcl_launcher import osutil, versions
from mcl_launcher.instance_manager import prepare_instance


def test_remove_tree_handles_read_only_files(tmp_path):
    folder = tmp_path / "a" / "b"
    folder.mkdir(parents=True)
    jar = folder / "x.jar"
    jar.write_text("x")
    os.chmod(str(jar), stat.S_IREAD)
    os.chmod(str(folder), stat.S_IREAD | stat.S_IEXEC)
    assert osutil.remove_tree(str(tmp_path / "a")) == []
    assert not (tmp_path / "a").exists()


def test_link_dir_shares_files_and_removal_keeps_the_target(tmp_path):
    target = tmp_path / "saves"
    target.mkdir()
    (target / "w.txt").write_text("w")
    inst = tmp_path / "inst"
    inst.mkdir()
    link = inst / "saves"
    assert osutil.link_dir(str(target), str(link))
    assert (link / "w.txt").read_text() == "w"
    assert osutil.remove_tree(str(inst)) == []
    assert (target / "w.txt").exists()


def test_prepare_instance_replaces_an_empty_saves_folder_with_a_link(tmp_path):
    root = tmp_path / "mc"
    (root / "saves").mkdir(parents=True)
    (root / "saves" / "probe.txt").write_text("p")
    (root / "instances" / "forge_1.20.1" / "saves").mkdir(parents=True)
    path = prepare_instance("forge:1.20.1", {}, str(root))
    assert os.path.exists(os.path.join(path, "saves", "probe.txt"))


def test_delete_reports_what_could_not_be_removed(tmp_path, monkeypatch):
    folder = tmp_path / "versions" / "forge-1.20.1-47.4.28"
    folder.mkdir(parents=True)
    entry = {"name": "forge:1.20.1", "version": "forge:1.20.1", "id": "forge_1.20.1"}
    settings = {"explicitly_installed": [entry]}
    monkeypatch.setattr(versions, "remove_tree", lambda p: [(p, "locked")])
    failed = versions.delete_instance(str(tmp_path), settings, entry)
    assert failed and failed[0][1] == "locked"
    assert settings["explicitly_installed"] == [entry]


def test_legacy_console_encoding_is_fixed():
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1252", errors="strict")
    osutil.fix_encoding(stream)
    stream.write("\u2503 \u2191")
    stream.flush()
    assert "\u2503".encode("utf-8") in raw.getvalue()


def test_ansi_stripper_removes_colour_codes():
    out = io.StringIO()
    osutil.AnsiStripper(out).write("\033[1;32mgreen\033[0m")
    assert out.getvalue() == "green"
