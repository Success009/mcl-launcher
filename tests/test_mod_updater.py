import io
import json
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcl_launcher import mod_updater as mu


def jar_bytes(mod_id, version):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("fabric.mod.json", json.dumps({"id": mod_id, "version": version}))
    return buffer.getvalue()


def make_jar(path, mod_id, version):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(jar_bytes(mod_id, version))


def release(tag, mod_id, names, draft=False, prerelease=False):
    assets = []
    for name in names:
        data = jar_bytes(mod_id, clean(tag))
        assets.append({"name": name, "size": len(data), "browser_download_url": "http://x/" + name, "data": data})
    return {"tag_name": tag, "draft": draft, "prerelease": prerelease, "assets": assets}


def clean(tag):
    return mu.clean_tag(tag)


def fake_download(url, dest):
    name = url.rsplit("/", 1)[1]
    for r in RELEASES:
        for a in r["assets"]:
            if a["name"] == name:
                with open(dest, "wb") as f:
                    f.write(a["data"])
                return
    raise OSError("not found")


RELEASES = []


def run(tmp_path, releases, system="linux", downloader=fake_download, now=1000.0):
    RELEASES[:] = releases
    lines = []
    done = mu.update_folder(str(tmp_path / "inst"), releases_for=lambda repo: releases, downloader=downloader,
                            say=lines.append, system=system, now=now, state_path=str(tmp_path / "state.json"))
    return done, lines


MCR_FILES = ["MCR-26.1.2-beta.1.61-%s.jar" % s for s in ("linux", "windows", "mac", "universal")]


def mcr_setup(tmp_path, version="26.1.2-beta.1.60"):
    old = tmp_path / "inst" / "mods" / ("MCR-%s-linux.jar" % version)
    make_jar(old, "mcr", version)
    return old


def test_versions_compare_as_numbers():
    assert mu.numbers("26.1.2-beta.1.61") > mu.numbers("26.1.2-beta.1.60.13")
    assert mu.numbers("26.3-1.1.2") > mu.numbers("26.3-1.1.1")
    assert mu.numbers("1.0.230") > mu.numbers("1.0.229")


def test_only_the_same_minecraft_version_is_compatible():
    assert mu.compatible("26.1.2-beta.1.60", "26.1.2-beta.1.61")
    assert not mu.compatible("26.1.2-beta.1.60", "26.3-1.0.0")
    assert mu.compatible("1.0.230", "1.0.229")


def test_the_file_for_this_system_is_chosen():
    mod = mu.MODS["mcr"]
    r = release("26.1.2-beta.1.61", "mcr", MCR_FILES)
    assert mu.pick_asset(r["assets"], mod, "windows")["name"].endswith("-windows.jar")
    assert mu.pick_asset(r["assets"], mod, "mac")["name"].endswith("-mac.jar")
    only_universal = [a for a in r["assets"] if a["name"].endswith("universal.jar")]
    assert mu.pick_asset(only_universal, mod, "linux")["name"].endswith("-universal.jar")


def test_an_unnamed_jar_is_only_taken_for_single_file_mods():
    pt = release("v26.3-alpha.1.0", "playtogether", ["play-together-26.3-alpha.1.0.jar"])
    assert mu.pick_asset(pt["assets"], mu.MODS["playtogether"], "linux") is None
    century = release("v1.0.229", "century-civilization", ["CenturyCivilization-1.0.229.jar"])
    assert mu.pick_asset(century["assets"], mu.MODS["century-civilization"], "linux")


def test_update_replaces_the_old_jar_and_leaves_no_partial_file(tmp_path):
    old = mcr_setup(tmp_path)
    done, lines = run(tmp_path, [release("26.1.2-beta.1.61", "mcr", MCR_FILES)])
    mods = sorted(os.listdir(tmp_path / "inst" / "mods"))
    assert done == [("mcr", "26.1.2-beta.1.60", "26.1.2-beta.1.61")]
    assert mods == ["MCR-26.1.2-beta.1.61-linux.jar"] and not old.exists()


def test_windows_gets_the_windows_file(tmp_path):
    mcr_setup(tmp_path)
    run(tmp_path, [release("26.1.2-beta.1.61", "mcr", MCR_FILES)], system="windows")
    assert os.listdir(tmp_path / "inst" / "mods") == ["MCR-26.1.2-beta.1.61-windows.jar"]


def test_nothing_happens_without_one_of_the_mods(tmp_path):
    make_jar(tmp_path / "inst" / "mods" / "sodium.jar", "sodium", "1.0")
    called = []
    done = mu.update_folder(str(tmp_path / "inst"), releases_for=lambda r: called.append(r) or [],
                            say=print, now=1.0, state_path=str(tmp_path / "s.json"))
    assert done == [] and called == []


def test_same_or_newer_local_version_is_kept(tmp_path):
    make_jar(tmp_path / "inst" / "mods" / "CenturyCivilization-1.0.230.jar", "century-civilization", "1.0.230")
    done, _ = run(tmp_path, [release("v1.0.229", "century-civilization", ["CenturyCivilization-1.0.229.jar"])])
    assert done == [] and os.listdir(tmp_path / "inst" / "mods") == ["CenturyCivilization-1.0.230.jar"]


def test_other_minecraft_versions_are_not_installed(tmp_path):
    mcr_setup(tmp_path)
    done, _ = run(tmp_path, [release("26.3-beta.1.70", "mcr", ["MCR-26.3-beta.1.70-linux.jar"])])
    assert done == []


def test_noupdate_file_and_dev_flag_are_respected(tmp_path):
    mcr_setup(tmp_path)
    (tmp_path / "inst" / "config").mkdir()
    (tmp_path / "inst" / "config" / "mcr_dev.flag").write_text("")
    assert run(tmp_path, [release("26.1.2-beta.1.61", "mcr", MCR_FILES)])[0] == []
    os.remove(tmp_path / "inst" / "config" / "mcr_dev.flag")
    (tmp_path / "inst" / "mods" / "noupdate.txt").write_text("")
    assert run(tmp_path, [release("26.1.2-beta.1.61", "mcr", MCR_FILES)], now=5000.0)[0] == []


def test_drafts_and_prereleases_are_ignored(tmp_path):
    mcr_setup(tmp_path)
    done, _ = run(tmp_path, [release("26.1.2-beta.1.61", "mcr", MCR_FILES, prerelease=True),
                             release("26.1.2-beta.1.62", "mcr", MCR_FILES, draft=True)])
    assert done == []


def test_a_failed_download_keeps_the_old_jar_and_leaves_nothing(tmp_path):
    old = mcr_setup(tmp_path)

    def half(url, dest):
        with open(dest, "wb") as f:
            f.write(b"PK-not-complete")

    done, lines = run(tmp_path, [release("26.1.2-beta.1.61", "mcr", MCR_FILES)], downloader=half)
    assert done == [] and os.listdir(tmp_path / "inst" / "mods") == [old.name]
    assert any("Keeping" in line for line in lines)


def test_a_download_that_raises_keeps_the_old_jar(tmp_path):
    old = mcr_setup(tmp_path)

    def broken(url, dest):
        open(dest, "wb").write(b"x")
        raise OSError("network dropped")

    done, _ = run(tmp_path, [release("26.1.2-beta.1.61", "mcr", MCR_FILES)], downloader=broken)
    assert done == [] and os.listdir(tmp_path / "inst" / "mods") == [old.name]


def test_a_file_that_is_a_different_mod_is_refused(tmp_path):
    old = mcr_setup(tmp_path)
    wrong = release("26.1.2-beta.1.61", "othermod", MCR_FILES)
    done, _ = run(tmp_path, [wrong])
    assert done == [] and os.listdir(tmp_path / "inst" / "mods") == [old.name]


def test_old_partial_downloads_are_cleaned_up(tmp_path):
    mcr_setup(tmp_path)
    leftover = tmp_path / "inst" / "mods" / "MCR-26.1.2-beta.1.55-linux.jar.downloading"
    leftover.write_bytes(b"partial")
    os.utime(str(leftover), (1, 1))
    run(tmp_path, [])
    assert not leftover.exists()


def test_a_mod_is_not_checked_again_within_a_minute(tmp_path):
    mcr_setup(tmp_path)
    calls = []
    for moment in (1000.0, 1010.0, 1100.0):
        mu.update_folder(str(tmp_path / "inst"), releases_for=lambda r: calls.append(r) or [], say=print,
                         now=moment, state_path=str(tmp_path / "state.json"))
    assert len(calls) == 2


def test_offline_does_not_raise(tmp_path):
    mcr_setup(tmp_path)

    def offline(repo):
        raise OSError("no internet")

    assert mu.update_folder(str(tmp_path / "inst"), releases_for=offline, say=print, now=1.0,
                            state_path=str(tmp_path / "s.json")) == []


def test_setting_and_variable_turn_it_off(tmp_path, monkeypatch):
    mcr_setup(tmp_path)
    monkeypatch.setattr(mu, "update_folder", lambda *a, **k: ["ran"])
    assert mu.update_mods(str(tmp_path / "inst"), {"mod_auto_update": False}) == []
    assert mu.update_mods(str(tmp_path / "inst"), {}) == ["ran"]
    monkeypatch.setenv("MCL_NO_MOD_UPDATE", "1")
    assert mu.update_mods(str(tmp_path / "inst"), {}) == []
