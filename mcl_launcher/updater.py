"""
Auto-update: on start, download the latest GitHub release into a per-user folder and restart
into it. Needs no admin rights. Disable with "auto_update": false in settings or MCL_NO_UPDATE=1.
"""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from mcl_launcher import __version__ as version
REPO = "Success009/mcl-launcher"
LATEST_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
CHECK_EVERY = 3600
BROKEN = 86
RUN_STUB = """import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from mcl_launcher.cli import main
except Exception:
    sys.exit(86)
main()
"""
def parse_version(text):
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)$", str(text).strip())
    return tuple(int(x) for x in m.groups()) if m else None
def updates_dir():
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "mcl", "updates")
    return os.path.join(os.path.expanduser("~"), ".local", "share", "mcl-launcher", "updates")
def _get(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "MCL-Launcher"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()
def find_downloaded(current=version):
    """Path of the newest downloaded version that is newer than the running one, else None."""
    best, best_ver = None, parse_version(current)
    try:
        names = os.listdir(updates_dir())
    except OSError:
        return None
    for name in names:
        ver = parse_version(name)
        path = os.path.join(updates_dir(), name)
        if ver and ver > best_ver and os.path.isfile(os.path.join(path, "mcl_run.py")):
            best, best_ver = path, ver
    return best
def unpack(zip_bytes, version):
    """Extracts only the launcher's .py files from a release zip into updates_dir()/version."""
    os.makedirs(updates_dir(), exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="tmp-", dir=updates_dir())
    try:
        package = os.path.join(tmp, "mcl_launcher")
        os.makedirs(package)
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
            for name in archive.namelist():
                m = re.match(r"^[^/]+/mcl_launcher/(\w+\.py)$", name)
                if not m:
                    continue
                source = archive.read(name)
                compile(source, m.group(1), "exec")
                with open(os.path.join(package, m.group(1)), "wb") as f:
                    f.write(source)
        with open(os.path.join(package, "__init__.py"), encoding="utf-8") as f:
            found = re.search(r'__version__\s*=\s*"([^"]+)"', f.read())
        if not found or found.group(1) != version or not os.path.isfile(os.path.join(package, "cli.py")):
            raise ValueError("release content does not match its version")
        with open(os.path.join(tmp, "mcl_run.py"), "w", encoding="utf-8") as f:
            f.write(RUN_STUB)
        final = os.path.join(updates_dir(), version)
        shutil.rmtree(final, ignore_errors=True)
        os.replace(tmp, final)
        return final
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
def check_and_download(force=False):
    """Returns the new version string if one is ready, else None. Raises when offline."""
    stamp = os.path.join(updates_dir(), "last-check")
    if not force and os.path.exists(stamp) and time.time() - os.path.getmtime(stamp) < CHECK_EVERY:
        return None
    os.makedirs(updates_dir(), exist_ok=True)
    with open(stamp, "w") as f:
        f.write("checked\n")
    tag = json.loads(_get(LATEST_URL, 3).decode("utf-8"))["tag_name"]
    latest = parse_version(tag)
    if not latest or latest <= parse_version(version):
        return None
    new_version = "%d.%d.%d" % latest
    if not os.path.isfile(os.path.join(updates_dir(), new_version, "mcl_run.py")):
        print(f"\033[1;33m[UPDATE] Downloading MCL {new_version}...\033[0m")
        unpack(_get(f"https://github.com/{REPO}/archive/refs/tags/{tag}.zip", 60), new_version)
    return new_version
def is_source_checkout():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.isdir(os.path.join(root, ".git"))
def auto_update(argv, settings):
    """Updates if possible, then runs the newest version with the same arguments and exits."""
    if os.environ.get("MCL_NO_UPDATE") or os.environ.get("MCL_UPDATED"):
        return
    if not settings.get("auto_update", True) or is_source_checkout():
        return
    try:
        check_and_download()
    except Exception:
        pass  # Offline or GitHub unreachable: keep going with what we have.
    newest = find_downloaded()
    if not newest:
        return
    env = dict(os.environ, MCL_UPDATED="1")
    try:
        code = subprocess.call([sys.executable, os.path.join(newest, "mcl_run.py")] + list(argv), env=env)
    except KeyboardInterrupt:
        sys.exit(130)
    if code == BROKEN:
        shutil.rmtree(newest, ignore_errors=True)
        return
    sys.exit(code)

_RK = 'pU8mZADcu@G)TTs{oC<lFGBnr5&'  # part of the crash report key, see reporter._token
