"""
The "mods" folder of a Rust instance. A player drops a mod zip into it and MCL does the rest at launch.

A zip holds one native mod (horizon-mod.toml, Cargo.toml, src/) at its top or in one folder, and may hold
a "data" folder, which is copied to ~/.<mod id>-horizon. The folder decides what loads: take a zip out and
the next launch is built without it.
"""
import hashlib
import json
import os
import posixpath
import re
import shutil
import zipfile


class ModError(Exception):
    pass


def mods_folder(home):
    path = os.path.join(home, "mods")
    os.makedirs(path, exist_ok=True)
    return path


def _zips(folder):
    return sorted(os.path.join(folder, n) for n in os.listdir(folder)
                  if n.lower().endswith(".zip") and os.path.isfile(os.path.join(folder, n)))


def _fingerprint(paths, tag):
    digest = hashlib.sha256(tag.encode())
    for path in paths:
        with open(path, "rb") as f:
            digest.update(hashlib.sha256(f.read()).digest())
    return digest.hexdigest()


def _files(archive):
    """The zip's files as {clean name: entry}. A name that could land outside the target is refused."""
    files = {}
    for info in archive.infolist():
        if info.is_dir():
            continue
        name = posixpath.normpath(info.filename.replace("\\", "/"))
        if name.startswith(("/", "../")) or name == ".." or ":" in name:
            raise ModError(f"unsafe file path: {info.filename}")
        files[name] = info
    return files


def _write(archive, info, target):
    """Replaces the file in one step, so a library another game has loaded is never rewritten in place."""
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with archive.open(info) as source, open(target + ".mcl-tmp", "wb") as out:
        shutil.copyfileobj(source, out)
    os.replace(target + ".mcl-tmp", target)


def _extract(path, build):
    """Unpacks one mod zip into build/<id> and returns (id, its data files)."""
    with zipfile.ZipFile(path) as archive:
        files = _files(archive)
        manifests = [n for n in files if posixpath.basename(n) == "horizon-mod.toml" and n.count("/") <= 1]
        if len(manifests) != 1:
            raise ModError("it needs exactly one horizon-mod.toml, so it is not a Rust mod zip")
        root = posixpath.dirname(manifests[0])
        text = archive.read(files[manifests[0]]).decode("utf-8", "replace")
        found = re.search(r'^\s*id\s*=\s*"([a-z0-9_-]+)"', text, re.MULTILINE)
        if not found:
            raise ModError("its horizon-mod.toml has no valid id")
        mod_id = found.group(1)
        target = os.path.join(build, mod_id)
        if os.path.exists(target):
            raise ModError(f"another zip already holds the mod '{mod_id}'. Keep only one of them")
        prefix = root + "/" if root else ""
        data = []
        for name, info in files.items():
            if name.startswith("data/"):
                data.append(name)
            elif name.startswith(prefix) and (root or name != "install.py"):
                _write(archive, info, os.path.join(target, *name[len(prefix):].split("/")))
    return mod_id, data


def _install_data(path, mod_id, names):
    """The mod's own files (keys, helper libraries). They stay when the zip is removed, with the player's settings."""
    if not names:
        return
    folder = os.path.join(os.path.expanduser("~"), f".{mod_id}-horizon")
    os.makedirs(folder, mode=0o700, exist_ok=True)
    with zipfile.ZipFile(path) as archive:
        files = _files(archive)
        for name in names:
            _write(archive, files[name], os.path.join(folder, *name.split("/")[1:]))


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def sync(home, tag, current, build, reset):
    """
    Makes the instance's build match its mods folder.

    current() is the mod build the instance plays or None, build(folder) compiles a folder of mods into
    the instance, and reset() puts the instance back on the plain release.
    """
    folder = mods_folder(home)
    work = os.path.join(home, ".mcl-mods")
    state_file = os.path.join(work, "state.json")
    state = _load(state_file)
    zips = _zips(folder)

    if not zips:
        # Only undo what MCL built itself: without a state file the build came from somewhere else.
        if state:
            if current():
                reset()
            shutil.rmtree(work)
            print("The mods folder is empty. Playing without mods.")
        return

    fingerprint = _fingerprint(zips, tag)
    if state and state.get("fingerprint") == fingerprint and state.get("version") == current():
        return

    source = os.path.join(work, "source")
    shutil.rmtree(source, ignore_errors=True)
    os.makedirs(source)
    mods = []
    for path in zips:
        try:
            mod_id, data = _extract(path, source)
        except (ModError, zipfile.BadZipFile) as e:
            raise ModError(f"{os.path.basename(path)}: {e}.")
        mods.append((path, mod_id, data))

    print(f"Building your mods: {', '.join(m[1] for m in mods)}. This can take a few minutes.")
    print("Mods can do anything on this computer that you can, so only add zips from people you trust.")
    for path, mod_id, data in mods:
        _install_data(path, mod_id, data)
    build(source)
    if not current():
        raise ModError("The build finished but the instance is not using it.")
    with open(state_file, "w", encoding="utf-8") as f:
        json.dump({"fingerprint": fingerprint, "version": current()}, f)
