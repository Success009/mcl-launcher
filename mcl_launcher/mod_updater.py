"""
Keeps the author's mods up to date before the game starts: MCR, Play Together, Century Civilization.

Only the instance being launched is looked at, and only mods that are already in its mods folder.
A new release is downloaded as <name>.jar.downloading, so a stopped download leaves a harmless file that
Minecraft ignores. Only a complete, checked download replaces the old jar. Never raises.

Left alone: an instance whose mods folder has noupdate.txt, MCR when config/mcr_dev.flag exists, a local
version that is the same or newer, and releases for another Minecraft version.
Turn off with "mod_auto_update": false in settings, or MCL_NO_MOD_UPDATE=1.
"""
import json
import os
import re
import sys
import time
import urllib.request
import zipfile

from mcl_launcher.config import get_config_dir

MODS = {
    "mcr": {"name": "MCR", "repo": "Success009/Minecraft-Ranks", "prefix": "MCR-",
            "dev_flag": os.path.join("config", "mcr_dev.flag")},
    "playtogether": {"name": "Play Together", "repo": "Success009/Play-together-releases",
                     "prefix": "play-together-"},
    "century-civilization": {"name": "Century Civilization", "repo": "Success009/century-civilization-releases",
                             "prefix": "CenturyCivilization-", "single_jar": True},
}
CHECK_EVERY = 60  # seconds between checks of the same mod in the same instance (GitHub limits anonymous requests)
STALE_AFTER = 60  # a .downloading file this old is a leftover from an interrupted download
SUFFIX = ".downloading"


def system_name():
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "mac"
    return "linux"


def numbers(text):
    return tuple(int(x) for x in re.findall(r"\d+", text or ""))


def clean_tag(tag):
    return re.sub(r"^v(?=\d)", "", tag or "")


def compatible(local, remote):
    """Same Minecraft version: the part before the first dash must match, when both have one."""
    if "-" not in local or "-" not in remote:
        return True
    return local.split("-")[0] == remote.split("-")[0]


def read_mod(path):
    """(mod id, version) from a Fabric mod jar, else None."""
    try:
        with zipfile.ZipFile(path) as z:
            data = json.loads(z.read("fabric.mod.json").decode("utf-8-sig"))
        return str(data.get("id")), str(data.get("version"))
    except Exception:
        return None


def find_mods(mods_dir):
    """The author's mods in a mods folder: {mod id: (jar path, version)}. Only the top level, never disable/."""
    found = {}
    try:
        names = sorted(os.listdir(mods_dir))
    except OSError:
        return found
    for name in names:
        path = os.path.join(mods_dir, name)
        if not name.lower().endswith(".jar") or not os.path.isfile(path):
            continue
        info = read_mod(path)
        if info and info[0] in MODS:
            if info[0] not in found or numbers(info[1]) > numbers(found[info[0]][1]):
                found[info[0]] = (path, info[1])
    return found


def pick_asset(assets, mod, system):
    """The release file for this operating system, else the universal one, else (single-file mods) the only jar."""
    jars = [a for a in assets if a["name"].lower().endswith(".jar") and a["name"].startswith(mod["prefix"])]
    for suffix in ("-%s.jar" % system, "-universal.jar"):
        for a in jars:
            if a["name"].lower().endswith(suffix):
                return a
    if mod.get("single_jar") and len(jars) == 1:
        return jars[0]
    return None


def best_release(releases, mod, local_version, system):
    """(version, asset) of the highest compatible release that has a file for this system, else None."""
    best = None
    for r in releases:
        if r.get("draft") or r.get("prerelease"):
            continue
        version = clean_tag(r.get("tag_name", ""))
        asset = pick_asset(r.get("assets", []), mod, system)
        if not version or not asset or not compatible(local_version, version):
            continue
        if best is None or numbers(version) > numbers(best[0]):
            best = (version, asset)
    return best


def fetch_releases(repo):
    req = urllib.request.Request("https://api.github.com/repos/%s/releases?per_page=20" % repo,
                                 headers={"User-Agent": "MCL-Launcher", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=6) as response:
        return json.loads(response.read().decode("utf-8"))


def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "MCL-Launcher"})
    with urllib.request.urlopen(req, timeout=30) as response, open(dest, "wb") as f:
        while True:
            chunk = response.read(262144)
            if not chunk:
                return
            f.write(chunk)


def _remove(path):
    try:
        os.remove(path)
        return True
    except OSError:
        return False


def clean_leftovers(mods_dir, now):
    """Deletes broken partial downloads of these mods from earlier, interrupted updates."""
    try:
        names = os.listdir(mods_dir)
    except OSError:
        return
    prefixes = tuple(m["prefix"] for m in MODS.values())
    for name in names:
        path = os.path.join(mods_dir, name)
        if name.endswith(SUFFIX) and name.startswith(prefixes):
            try:
                if now - os.path.getmtime(path) > STALE_AFTER:
                    _remove(path)
            except OSError:
                pass


def apply_update(mods_dir, old_path, mod_id, asset, downloader=download):
    """Downloads, checks, then swaps. Returns True when the new jar is in place. The old jar is kept on any failure."""
    tmp = os.path.join(mods_dir, asset["name"] + SUFFIX)
    final = os.path.join(mods_dir, asset["name"])
    try:
        downloader(asset["browser_download_url"], tmp)
        if asset.get("size") and os.path.getsize(tmp) != asset["size"]:
            raise OSError("incomplete download")
        info = read_mod(tmp)
        if not info or info[0] != mod_id:
            raise OSError("the downloaded file is not this mod")
        if old_path != final and not _remove(old_path):
            raise OSError("the old file is in use")
        os.replace(tmp, final)
        return True
    except Exception:
        _remove(tmp)
        return False


def _load_state(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save_state(path, state):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f)
    except OSError:
        pass


def update_folder(work_dir, releases_for=fetch_releases, downloader=download, say=print,
                  system=None, now=None, state_path=None):
    """Updates the author's mods in work_dir/mods. Returns a list of (mod id, old version, new version)."""
    mods_dir = os.path.join(work_dir, "mods")
    now = time.time() if now is None else now
    system = system or system_name()
    if not os.path.isdir(mods_dir) or os.path.exists(os.path.join(mods_dir, "noupdate.txt")):
        return []
    found = find_mods(mods_dir)
    if not found:
        return []
    clean_leftovers(mods_dir, now)
    state_path = state_path or os.path.join(get_config_dir(), "mod-check.json")
    state = _load_state(state_path)
    cache, done = {}, []
    for mod_id, (path, local) in found.items():
        mod = MODS[mod_id]
        if mod.get("dev_flag") and os.path.exists(os.path.join(work_dir, mod["dev_flag"])):
            continue
        key = "%s|%s" % (mods_dir, mod_id)
        if now - state.get(key, 0) < CHECK_EVERY:
            continue
        state[key] = now
        try:
            if mod["repo"] not in cache:
                cache[mod["repo"]] = releases_for(mod["repo"])
            best = best_release(cache[mod["repo"]], mod, local, system)
        except Exception:
            continue  # offline or rate limited: launch with what is there
        if not best or numbers(best[0]) <= numbers(local):
            continue
        version, asset = best
        say("\033[1;36m[MODS] Updating %s %s -> %s (%.1f MB)...\033[0m" % (
            mod["name"], local, version, (asset.get("size") or 0) / 1048576))
        if apply_update(mods_dir, path, mod_id, asset, downloader):
            say("\033[1;32m[MODS] %s is now %s.\033[0m" % (mod["name"], version))
            done.append((mod_id, local, version))
        else:
            say("\033[1;33m[MODS] Could not update %s. Keeping %s.\033[0m" % (mod["name"], local))
    _save_state(state_path, state)
    return done


def update_mods(work_dir, settings):
    """Called by the launcher right before the game starts. Never raises."""
    try:
        if os.environ.get("MCL_NO_MOD_UPDATE") or not settings.get("mod_auto_update", True):
            return []
        return update_folder(work_dir)
    except Exception:
        return []
