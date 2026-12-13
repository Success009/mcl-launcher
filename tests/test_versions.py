import io
import os
import sys
import zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mcl_launcher import updater, versions
from mcl_launcher.instance_manager import prepare_instance
def make(root, *folders):
    for f in folders:
        os.makedirs(os.path.join(str(root), "versions", f))
def item(version, iid=None):
    return {"name": version, "version": version, "id": iid or version.replace(":", "_")}
def test_forge_uses_dash_format(tmp_path):
    make(tmp_path, "1.20.1", "forge-1.20.1-47.4.28")
    root = str(tmp_path)
    assert versions.resolve_local_version_id("forge:1.20.1", root) == "forge:1.20.1-47.4.28"
    assert versions.resolve_local_version_id("forge:1.20.1:47.4.28", root) == "forge:1.20.1-47.4.28"
def test_newest_build_wins_and_versions_do_not_mix(tmp_path):
    make(tmp_path, "fabric-1.21-0.9.0", "fabric-1.21-0.19.4", "fabric-1.21.8-0.20.0",
         "neoforge-21.1.77", "forge-1.21.1-52.0.1")
    root = str(tmp_path)
    assert versions.resolve_local_version_id("fabric:1.21", root) == "fabric:1.21:0.19.4"
    assert versions.resolve_local_version_id("neoforge:1.21.1", root) == "neoforge:21.1.77"
    assert versions.resolve_local_version_id("forge:1.21.1", root) == "forge:1.21.1-52.0.1"
    assert not versions.matches("forge:1.21.1", "neoforge-21.1.77")
    assert versions.mc_version_of("neoforge:1.21.1") == "1.21.1"
def test_delete_keeps_other_loaders_and_shared_worlds(tmp_path):
    root = str(tmp_path)
    make(tmp_path, "1.20.1", "forge-1.20.1-47.4.28", "neoforge-1.20.1-47.1.106")
    forge, neo = item("forge:1.20.1"), item("neoforge:1.20.1")
    settings = {"explicitly_installed": [forge, neo]}
    instance = prepare_instance(forge["id"], {}, root)
    world = os.path.join(instance, "saves", "world.txt")
    with open(world, "w") as f:
        f.write("keep me")
    versions.delete_instance(root, settings, forge)
    assert sorted(os.listdir(os.path.join(root, "versions"))) == ["1.20.1", "neoforge-1.20.1-47.1.106"]
    assert not os.path.exists(instance)
    assert os.path.isfile(os.path.join(root, "saves", "world.txt"))
    assert settings["explicitly_installed"] == [neo]
def test_delete_copy_keeps_shared_version(tmp_path):
    make(tmp_path, "forge-1.20.1-47.4.28")
    first, second = item("forge:1.20.1"), item("forge:1.20.1", "forge_1.20.1_2")
    versions.delete_instance(str(tmp_path), {"explicitly_installed": [first, second]}, second)
    assert os.listdir(os.path.join(str(tmp_path), "versions")) == ["forge-1.20.1-47.4.28"]
def release_zip(version):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("repo-x/mcl_launcher/__init__.py", '__version__ = "%s"\n' % version)
        z.writestr("repo-x/mcl_launcher/cli.py", "def main():\n    pass\n")
        z.writestr("repo-x/mcl_launcher/../evil.py", "x = 1\n")
    return buffer.getvalue()
def test_update_unpacks_and_is_found(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "updates_dir", lambda: str(tmp_path / "up"))
    path = updater.unpack(release_zip("9.0.0"), "9.0.0")
    assert updater.find_downloaded("1.1.0") == path
    assert updater.find_downloaded("9.0.0") is None
    assert sorted(os.listdir(path)) == ["mcl_launcher", "mcl_run.py"]
    assert not (tmp_path / "up" / "evil.py").exists()
def test_update_rejects_wrong_version(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "updates_dir", lambda: str(tmp_path / "up"))
    try:
        updater.unpack(release_zip("8.0.0"), "9.0.0")
    except ValueError:
        pass
    else:
        raise AssertionError("mismatched release was accepted")
    assert os.listdir(str(tmp_path / "up")) == []
