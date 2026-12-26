"""
Rust editions of Minecraft (Horizon), as MCL instances with the version ID rust:<release tag>.

MCL does not download Horizon itself. It runs the command line of horizon-atlas, an unofficial
Horizon launcher that can play under an offline name (https://github.com/nezbut/horizon-atlas).
"""
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

from mcl_launcher import rust_mods
from mcl_launcher.config import get_config_dir

PREFIX = "rust:"
RELEASES = "https://github.com/nezbut/horizon-atlas/releases/latest/download/"
BUILDER_URL = "https://github.com/horizon-rust/horizon/releases/download/launcher%400.2.123/horizon-launcher-linux-x86_64.tar.gz"
BUILDER_SHA256 = "abbc53360ae94e3e9613c42af239c6dc657cf36d911cc475313a5f3e1f10f1e5"
# Horizon's source states which Minecraft version it is built from. A release tag ends in its commit.
VERSION_SOURCE = "https://raw.githubusercontent.com/horizon-rust/horizon/{}/crates/horizon-core/src/version.rs"
# 26.3, for playing with people on it. Horizon's launchers no longer offer this build, but its files are
# still published, so MCL installs it itself and checks them against the checksums below.
KEPT_TAG = "nightly-2026-12-20-c666da0"
KEPT_RELEASE = {"tag": KEPT_TAG, "name": "Nightly 2026-12-20 · c666da0", "date": "2026-12-20", "available_here": True}
KEPT_URL = "https://github.com/horizon-rust/horizon/releases/download/nightly-2026-12-20/"
KEPT_SHA256 = {
    "horizon-linux-x86_64.tar.gz": "8c3bbbec807e5b5c3685436afee7d4112fdf83657eb3982ca9b8c0fe3a0d02bc",
    "horizon-windows-x64.zip": "0bc9b6953a1de74ce973a91fd2e025158d3552fa7a0dfa10c295c5a40a8def4b",
    "horizon-windows-arm64.zip": "6c008cc50e98e09abe6a3e083916980f7ced683bb504c58cd7a71362ca40c568",
}


class RustError(Exception):
    pass


def is_rust(version):
    return str(version).startswith(PREFIX)


def tag_of(version):
    return str(version)[len(PREFIX):]


def _asset():
    """(release archive, program inside it) for this computer."""
    machine = platform.machine().lower()
    if sys.platform.startswith("linux") and machine in ("x86_64", "amd64"):
        return "horizon-launcher-linux-x86_64.tar.gz", "horizon-launcher"
    if sys.platform.startswith("win"):
        arch = "arm64" if machine == "arm64" else "x64"
        return f"horizon-launcher-windows-{arch}.zip", "horizon-launcher.exe"
    raise RustError("Rust versions are supported by MCL on Linux (x86-64) and Windows only.")


def find_launcher():
    """The horizon-atlas program if it is already on this computer, else None."""
    name = "horizon-atlas.exe" if sys.platform.startswith("win") else "horizon-atlas"
    for path in (os.environ.get("MCL_HORIZON"), os.path.join(get_config_dir(), "horizon", name), shutil.which("horizon-atlas")):
        if path and os.path.isfile(path):
            return path
    return None


def _fetch(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "MCL-Launcher"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def ensure_launcher():
    """Returns the horizon-atlas program, downloading and checksum-checking it the first time."""
    found = find_launcher()
    if found:
        return found
    asset, member = _asset()
    print("Downloading the Rust launcher (first time only)...")
    try:
        sums = _fetch(RELEASES + "SHA256SUMS").decode("utf-8")
        data = _fetch(RELEASES + asset)
    except OSError as e:
        raise RustError(f"Could not download the Rust launcher: {e}")
    expected = {parts[1].lstrip("*"): parts[0] for parts in (line.split() for line in sums.splitlines()) if len(parts) == 2}
    if hashlib.sha256(data).hexdigest() != expected.get(asset):
        raise RustError("The downloaded Rust launcher failed its checksum check.")
    if asset.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            program = archive.read(member)
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
            program = archive.extractfile(member).read()
    folder = os.path.join(get_config_dir(), "horizon")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "horizon-atlas.exe" if member.endswith(".exe") else "horizon-atlas")
    with open(path + ".tmp", "wb") as f:
        f.write(program)
    os.chmod(path + ".tmp", 0o755)
    os.replace(path + ".tmp", path)
    return path


def _query(*args, timeout=None):
    """Runs a launcher command quietly and returns its output."""
    res = subprocess.run([ensure_launcher(), *args], capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
    if res.returncode != 0:
        raise RustError((res.stderr or res.stdout).strip() or f"horizon-atlas {args[0]} failed")
    return res.stdout


def _json(*args, timeout=None):
    try:
        return json.loads(_query(*args, "--json", timeout=timeout))
    except ValueError:
        raise RustError(f"horizon-atlas {args[0]} gave an answer MCL cannot read.")


def ensure_builder():
    """
    The program that compiles mods. horizon-atlas cannot read the build files of newer Nightlies, so on
    Linux x86-64 this is Horizon's own launcher, pinned and checksum-checked.
    """
    if not (sys.platform.startswith("linux") and platform.machine().lower() in ("x86_64", "amd64")):
        return ensure_launcher()
    path = os.path.join(get_config_dir(), "horizon", "builder", "horizon-launcher")
    if os.path.isfile(path):
        return path
    print("Downloading the Horizon mod builder (first time only)...")
    try:
        data = _fetch(BUILDER_URL)
    except OSError as e:
        raise RustError(f"Could not download the mod builder: {e}")
    if hashlib.sha256(data).hexdigest() != BUILDER_SHA256:
        raise RustError("The downloaded mod builder failed its checksum check.")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        member = next(m for m in archive.getmembers() if os.path.basename(m.name) == "horizon-launcher")
        program = archive.extractfile(member).read()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as f:
        f.write(program)
    os.chmod(path + ".tmp", 0o755)
    os.replace(path + ".tmp", path)
    return path


def _build_mods(folder, name, tag):
    output = _stream("native-build", folder, "--instance", name, "--version", tag, "--trust-native-code",
                     program=ensure_builder())
    # The builder succeeds even when it leaves a mod out, so that has to be caught here.
    off = [line.strip() for line in output.splitlines() if " is switched off here" in line]
    if off:
        raise RustError(" ".join(off))


def _stream(*args, program=None):
    """Runs a launcher command, showing its progress, and returns what it printed."""
    proc = subprocess.Popen([program or ensure_launcher(), *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    lines = []
    for line in proc.stdout:
        print(line, end="", flush=True)
        lines.append(line)
    if proc.wait() != 0:
        error = RustError(f"horizon-atlas {args[0]} failed (exit code {proc.returncode}).")
        error.output = "".join(lines)  # what the launcher printed, so the caller can read the reason
        raise error
    return "".join(lines)


def available_releases():
    """Releases that have a build for this computer, newest first, and the kept 26.3."""
    releases = [r for r in _json("versions") if r.get("available_here")]
    if _kept_asset() and all(r["tag"] != KEPT_TAG for r in releases):
        releases.append(dict(KEPT_RELEASE))
    return releases


def _kept_asset():
    """The kept release's file for this computer, or None."""
    machine = platform.machine().lower()
    if sys.platform.startswith("linux") and machine in ("x86_64", "amd64"):
        return "horizon-linux-x86_64.tar.gz"
    if sys.platform.startswith("win"):
        return f"horizon-windows-{'arm64' if machine == 'arm64' else 'x64'}.zip"
    return None


def _versions_dir():
    """Where the Rust launcher keeps its installed versions."""
    home = os.environ.get("HORIZON_LAUNCHER_HOME")
    if not home:
        if sys.platform.startswith("win"):
            base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
        else:
            base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        home = os.path.join(base, "horizon-launcher")
    return os.path.join(home, "versions")


def _download(url, path):
    """Saves url to path, showing progress, and returns its SHA-256."""
    req = urllib.request.Request(url, headers={"User-Agent": "MCL-Launcher"})
    digest, done, shown = hashlib.sha256(), 0, -1
    with urllib.request.urlopen(req, timeout=60) as response, open(path, "wb") as f:
        total = int(response.headers.get("Content-Length") or 0)
        while True:
            block = response.read(65536)
            if not block:
                break
            f.write(block)
            digest.update(block)
            done += len(block)
            percent = done * 100 // total if total else 0
            if percent >= shown + 10:
                shown = percent
                print(f"  {done // 1048576} MB ({percent}%)", flush=True)
    return digest.hexdigest()


def _unpack(archive, folder):
    if archive.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            z.extractall(folder)
        return
    with tarfile.open(archive, mode="r:gz") as t:
        t.extractall(folder, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))


def _install_kept():
    """Puts the kept release where the Rust launcher looks, the way it installs one itself."""
    asset = _kept_asset()
    if not asset:
        raise RustError("This Rust version is not built for this computer.")
    ensure_launcher()
    versions = _versions_dir()
    os.makedirs(versions, exist_ok=True)
    target = os.path.join(versions, KEPT_TAG)
    work = tempfile.mkdtemp(prefix=".mcl-", dir=versions)
    try:
        print("Downloading Rust 26.3...")
        archive = os.path.join(work, asset)
        if _download(KEPT_URL + asset, archive) != KEPT_SHA256[asset]:
            raise RustError("The downloaded Rust 26.3 failed its checksum check.")
        _unpack(archive, work)
        unpacked = os.path.join(work, asset.replace(".tar.gz", "").replace(".zip", ""))
        # A folder without the mark is left over from an install that did not finish.
        if os.path.isdir(target):
            shutil.rmtree(target)
        os.rename(unpacked, target)
        with open(os.path.join(target, ".installed"), "w"):
            pass
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if KEPT_TAG not in (installed_tags() or []):
        shutil.rmtree(target, ignore_errors=True)
        raise RustError("The Rust launcher does not see the downloaded 26.3. Its data folder may have been moved.")


def installed_tags():
    """Installed release tags, or None if the launcher does not answer. Works offline, and never downloads it."""
    if not find_launcher():
        return []
    try:
        return _json("versions", "--installed", timeout=10).get("installed", [])
    except subprocess.TimeoutExpired:
        print("The Rust launcher is not answering. Rust versions are listed without checking them.")
        return None
    except (RustError, OSError):
        return []


def is_installed(item):
    """Whether this item's release is on disk. Reads the folder, so the menu never waits for the launcher."""
    release = item.get("release_dir") if isinstance(item, dict) else None
    return os.path.isdir(release) if release else True


def built_version(item):
    """The mod build the item's instance plays ("native-..."), or None. Read from the launcher's own file."""
    release = item.get("release_dir")
    if not release:
        return None
    path = os.path.join(os.path.dirname(os.path.dirname(release)), "instances.json")
    try:
        with open(path, encoding="utf-8") as f:
            version = json.load(f)["instances"][item["horizon"]]["version"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return version if str(version).startswith("native-") else None


def _instance(name):
    return next((i for i in _json("instance", "list") if i.get("name") == name), None)


def unique_name(base, settings, item):
    taken = {i.get("name") for i in settings.get("explicitly_installed", []) if i is not item}
    name, number = base, 1
    while name in taken:
        number += 1
        name = f"{base} ({number})"
    return name


def install(item, settings, minecraft_dir):
    """Downloads the release, prepares it from Minecraft's own files and names the MCL instance."""
    tag = tag_of(item["version"])
    if tag not in (installed_tags() or []):
        if tag == KEPT_TAG:
            _install_kept()
        else:
            _stream("install", tag)
        # Kept in the settings, so it is still known if preparing fails and is tried again.
        settings.setdefault("rust_downloaded", []).append(tag)
    item["fetched"] = tag in settings.get("rust_downloaded", [])

    output = _stream_prepare(tag, minecraft_dir)
    found = re.search(r"horizon-client[\\/]+([0-9][0-9.]*)\s*$", output, re.MULTILINE)
    mc = found.group(1) if found else ""
    folder = re.search(r"resources:\s*(.+?[\\/]versions[\\/]" + re.escape(tag) + r")[\\/]", output)
    item["release_dir"] = folder.group(1) if folder else ""

    if settings.get("isolate_instances", True):
        name = "mcl-" + item["id"].replace("rust_", "", 1)
        if not _instance(name):
            _query("instance", "create", name)
        _query("instance", "version", name, tag)
        item["horizon"] = name
        item["home"] = (_instance(name) or {}).get("home", "")
        if item["home"]:
            rust_mods.mods_folder(item["home"])

    item["mc"] = mc
    item["name"] = unique_name(f"{mc or tag} (Rust)", settings, item)


def missing_minecraft(output):
    """The Minecraft version Horizon says it cannot find ("Minecraft 26.4.1 was not found"), else None."""
    found = re.search(r"Minecraft (\d+(?:\.\d+)+) was not found", output or "")
    return found.group(1) if found else None


def _stream_prepare(tag, minecraft_dir):
    """Prepare needs a Minecraft install. If it has none that fits, MCL fetches that version and retries."""
    args = ("prepare", "--version", tag, "--minecraft", minecraft_dir)
    fetched = set()
    while True:
        try:
            return _stream(*args)
        except RustError as e:
            # Horizon names the exact version it needs. Our own lookup is only a fallback, because it
            # can fail or be wrong, and then a player who has some other version never gets this one.
            needed = missing_minecraft(getattr(e, "output", "")) or minecraft_version_of(tag)
            if not needed or needed in fetched or os.path.isfile(os.path.join(minecraft_dir, "versions", needed, needed + ".jar")):
                raise
            fetched.add(needed)
            print(f"Downloading Minecraft {needed}, which this release is built from...")
            subprocess.run([sys.executable, "-m", "portablemc", "--main-dir", minecraft_dir, "start", needed, "--dry"], check=True)


def minecraft_version_of(tag):
    """The Minecraft version a release is built from: from its source, else its patch notes, else None."""
    commit = tag.rsplit("-", 1)[-1]
    if re.fullmatch(r"[0-9a-f]{7,40}", commit):
        try:
            source = _fetch(VERSION_SOURCE.format(commit), timeout=10).decode("utf-8", "replace")
        except OSError:
            source = ""
        found = re.search(r'VERSION_ID: &str = "([0-9][\w.\-]*)"', source)
        if found:
            return found.group(1)
    try:
        text = _query("notes", tag)
    except RustError:
        text = ""
    found = re.search(r"(?:Minecraft(?: Java Edition)?|Java Edition)\s+(\d+\.\d+(?:\.\d+)?)", text)
    return found.group(1) if found else None


def offline_name(username):
    """Horizon names are 3 to 16 letters, digits or _."""
    return re.sub(r"[^A-Za-z0-9_]", "_", username or "Player")[:16].ljust(3, "_")


def _play_as(username):
    name = offline_name(username)
    known = [n["name"] for n in _json("offline", "list").get("names", [])]
    if name not in known:
        _query("offline", "add", name)
    _query("offline", "select", name)


def play_command(item):
    # A mod build is its own "native-..." version on the instance. Asking for the plain release would skip the mods.
    version = (item.get("horizon") and built_version(item)) or tag_of(item["version"])
    cmd = [ensure_launcher(), "play", "--version", version]
    if item.get("horizon"):
        cmd += ["--instance", item["horizon"]]
    return cmd


def sync_mods(item):
    """Builds what is in the instance's mods folder, if it changed since the last launch."""
    name = item.get("horizon")
    if not name:
        return
    home = item.get("home") or (_instance(name) or {}).get("home")
    if not home:
        return
    tag = tag_of(item["version"])
    rust_mods.sync(
        home, tag,
        current=lambda: built_version(item),
        build=lambda folder: _build_mods(folder, name, tag),
        reset=lambda: _query("instance", "version", name, tag))


def launch(item, settings, mode="background"):
    try:
        sync_mods(item)
    except (RustError, rust_mods.ModError, OSError) as e:
        print(f"\033[1;31mCould not load the mods for {item['name']}: {e}\033[0m")
        if sys.stdin.isatty():
            input("Fix or remove the zip in the mods folder. Press Enter to go back.")
        return
    try:
        _play_as(settings.get("username", "Player"))
        cmd = play_command(item)
        if mode != "background":
            print(f"\033[1;32mLaunching {item['name']} in foreground...\033[0m")
            subprocess.run(cmd)
            return
    except (RustError, OSError) as e:
        print(f"\033[1;31mCould not start {item['name']}: {e}\033[0m")
        return
    from mcl_launcher.restart_watch import detach_kwargs
    print(f"\033[1;32mLaunching {item['name']} in background... Closing terminal tab.\033[0m")
    os.makedirs(get_config_dir(), exist_ok=True)
    with open(os.path.join(get_config_dir(), "last-launch.log"), "w", encoding="utf-8") as log:
        subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **detach_kwargs())
    sys.exit(0)


def _remove_release(item):
    """Removes a release MCL downloaded. Horizon refuses to remove its selected one, so MCL does that itself."""
    tag = tag_of(item["version"])
    try:
        _query("remove", tag)
    except RustError as e:
        folder = item.get("release_dir", "")
        if "In use by Horizon." not in str(e) or os.path.basename(folder) != tag:
            raise
        shutil.rmtree(folder)


def delete(settings, item):
    """Removes the instance (its folder goes to the Trash) and the release if MCL downloaded it and nothing else uses it."""
    others = [i for i in settings.get("explicitly_installed", []) if i is not item and i != item]
    failed = []
    name = item.get("horizon")
    try:
        if name and not any(o.get("horizon") == name for o in others) and _instance(name):
            _query("instance", "delete", name)
        shared = any(o.get("version") == item["version"] for o in others)
        if item.get("fetched") and not shared and tag_of(item["version"]) in (installed_tags() or []):
            _remove_release(item)
            downloaded = settings.get("rust_downloaded", [])
            settings["rust_downloaded"] = [t for t in downloaded if t != tag_of(item["version"])]
    except (RustError, OSError) as e:
        failed.append((item["name"], str(e)))
    if not failed and item in settings.get("explicitly_installed", []):
        settings["explicitly_installed"].remove(item)
    return failed
