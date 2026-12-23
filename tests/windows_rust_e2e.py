"""
Real Rust install on Windows, run by .github/workflows/windows-rust.yml with the bundled Python.
It uses the installed copy of MCL and real downloads, so pytest does not collect it.
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.environ["LOCALAPPDATA"], "mcl-launcher"))

from mcl_launcher import rust  # noqa: E402
from mcl_launcher.config import get_minecraft_dir  # noqa: E402
from mcl_launcher.osutil import setup_console  # noqa: E402


def check(condition, text):
    print(("OK   " if condition else "FAIL ") + text, flush=True)
    if not condition:
        sys.exit(1)


setup_console()
releases = rust.available_releases()
check(releases, "a Rust release is built for Windows")
tag = releases[0]["tag"]
mc = rust.minecraft_version_of(tag)
item = {"name": "rust:" + tag, "version": "rust:" + tag, "id": "rust_" + tag}
settings = {"explicitly_installed": [item], "username": "MclTest"}

rust.install(item, settings, get_minecraft_dir())
check(item["name"] == mc + " (Rust)", "instance is named " + item["name"])
check(item["mc"] == mc, "Minecraft version was read from the prepare output")
check(os.path.isdir(item["release_dir"]), "release folder found: " + item["release_dir"])
check(os.path.isdir(item["home"]), "instance folder found: " + item["home"])
check(tag in rust.installed_tags(), "release is listed as installed")

rust._play_as(settings["username"])
print("--- play (this runner has no graphics card, so the output is only for reading)", flush=True)
try:
    result = subprocess.run(rust.play_command(item), capture_output=True, encoding="utf-8", errors="replace", timeout=90)
    print("exit code", result.returncode)
    print((result.stdout + result.stderr)[-3000:])
except subprocess.TimeoutExpired:
    print("still running after 90 seconds")
subprocess.run(["taskkill", "/F", "/IM", "horizon-client.exe"], capture_output=True)

failed = rust.delete(settings, item)
check(not failed, "delete worked %s" % failed)
check(tag not in rust.installed_tags(), "release was removed")
check(not settings["explicitly_installed"], "instance left the list")
