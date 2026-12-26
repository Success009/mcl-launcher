"""
Real Rust install on Windows, run by .github/workflows/windows-rust.yml with the bundled Python.
It uses the installed copy of MCL and real downloads, so pytest does not collect it.
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.environ["LOCALAPPDATA"], "mcl-launcher"))

from mcl_launcher import rust  # noqa: E402
from mcl_launcher.config import get_minecraft_dir  # noqa: E402
from mcl_launcher.osutil import setup_console  # noqa: E402
from mcl_launcher.restart_watch import detach_kwargs  # noqa: E402


def check(condition, text):
    print(("OK   " if condition else "FAIL ") + text, flush=True)
    if not condition:
        sys.exit(1)


setup_console()
releases = rust.available_releases()
check(releases, "a Rust release is built for Windows")
check(any(r["tag"] == rust.KEPT_TAG for r in releases), "26.3 is offered")
for tag in (releases[0]["tag"], rust.KEPT_TAG):
    print("=== " + tag, flush=True)
    item = {"name": "rust:" + tag, "version": "rust:" + tag, "id": "rust_" + tag}
    settings = {"explicitly_installed": [item], "username": "MclTest"}

    rust.install(item, settings, get_minecraft_dir())
    mc = item["mc"]
    check(mc and mc[0].isdigit(), "Minecraft version was read from the prepare output: " + mc)
    check(item["name"] == mc + " (Rust)", "instance is named " + item["name"])
    check(os.path.isfile(os.path.join(get_minecraft_dir(), "versions", mc, mc + ".jar")),
          "Minecraft %s is on disk" % mc)
    check(os.path.isdir(item["release_dir"]), "release folder found: " + item["release_dir"])
    check(os.path.isdir(item["home"]), "instance folder found: " + item["home"])
    check(tag in rust.installed_tags(), "release is listed as installed")

    rust._play_as(settings["username"])
    print("--- play (this runner has no graphics card, so the output is only for reading)", flush=True)
    # The output goes to a file: the game is a child of the launcher and would keep a pipe open.
    log_path = os.path.join(os.environ["TEMP"], "rust-play.log")
    with open(log_path, "w", encoding="utf-8") as log:
        game = subprocess.Popen(rust.play_command(item), stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **detach_kwargs())
    try:
        print("exit code", game.wait(timeout=90))
    except subprocess.TimeoutExpired:
        print("still running after 90 seconds")
    tasks = subprocess.run(["tasklist"], capture_output=True, text=True, errors="replace").stdout
    print([line.split()[:2] for line in tasks.splitlines() if "horizon" in line.lower()])
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(game.pid)], capture_output=True)
    subprocess.run(["taskkill", "/F", "/T", "/IM", "horizon-client.exe"], capture_output=True)
    time.sleep(5)
    with open(log_path, encoding="utf-8", errors="replace") as log:
        print(log.read()[-3000:])

    failed = rust.delete(settings, item)
    check(not failed, "delete worked %s" % failed)
    check(tag not in rust.installed_tags(), "release was removed")
    check(not settings["explicitly_installed"], "instance left the list")
