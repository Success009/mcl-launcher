"""
"mcl log [N]": sends the N-th newest game log (1 = latest) as a GitHub issue.
Logs of every instance and of the global Minecraft folder are ranked together.
The game's crash report for that run is attached when there is one.
Everything is scrubbed by reporter.scrub before it is saved or sent.
"""
import glob
import gzip
import os
import platform
import re
import time

from mcl_launcher import __version__, reporter
from mcl_launcher.config import get_minecraft_dir

LOG_CHARS = 40000
CRASH_CHARS = 15000
NEAR = 600  # seconds: files written this close together belong to the same run
_DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})-(\d+)\.log\.gz$")


def _mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0


def _day(stamp):
    return time.strftime("%Y-%m-%d", time.localtime(stamp))


def find_logs(minecraft_dir=None, config_dir=None):
    """All game logs, newest first, as (path, instance name, game folder)."""
    minecraft_dir = minecraft_dir or get_minecraft_dir()
    config_dir = config_dir or reporter.get_config_dir()
    folders = [(minecraft_dir, "global")]
    instances = os.path.join(minecraft_dir, "instances")
    if os.path.isdir(instances):
        folders += [(os.path.join(instances, n), n) for n in os.listdir(instances)]

    found = []
    for folder, name in folders:
        logs = os.path.join(folder, "logs")
        if not os.path.isdir(logs):
            continue
        for file in os.listdir(logs):
            path = os.path.join(logs, file)
            dated = _DATED.match(file)
            if dated:
                key = (dated.group(1), _mtime(path), int(dated.group(2)))
            elif file == "latest.log":
                key = (_day(_mtime(path)), _mtime(path), 10 ** 9)
            else:
                continue
            found.append((key, path, name, folder))
    found.sort(reverse=True)
    result = [(path, name, folder) for _, path, name, folder in found]

    # A game that dies before it starts logging (for example bad Java options) only leaves its output.
    output = os.path.join(config_dir, "last-game-output.log")
    newest = max([_mtime(item[0]) for item in result] or [0])
    if os.path.isfile(output) and _mtime(output) > newest + NEAR:
        result.insert(0, (output, "launcher", None))
    return result


def read_log(path, limit=LOG_CHARS):
    """The end of a log, plain or gzipped."""
    opener = gzip.open if path.endswith(".gz") else open
    text = ""
    with opener(path, "rt", encoding="utf-8", errors="replace") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                return text
            text = (text + chunk)[-limit:]


def crash_report_for(path, folder):
    """The game's crash report from the same run as this log, or None."""
    if not folder:
        return None
    reports = glob.glob(os.path.join(glob.escape(folder), "crash-reports", "*.txt"))
    near = [r for r in reports if abs(_mtime(r) - _mtime(path)) <= NEAR]
    # A rotated log is compressed at the next launch, so its time only fits latest.log.
    if path.endswith(".gz") or not near:
        return None
    return max(near, key=_mtime)


def build(number, path, name, folder):
    """Returns (title, body, fingerprint), scrubbed."""
    text = read_log(path)
    fp = reporter.fingerprint("log", name, None, text[-2000:])
    stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(_mtime(path)))
    title = "[log] %s: %s [%s]" % (name, stamp, fp)
    parts = [
        "Sent with `mcl log %d` by MCL %s" % (number, __version__),
        "",
        "- OS: %s" % platform.platform(),
        "- Instance: `%s`" % name,
        "- File: `%s`" % os.path.basename(path),
    ]
    crash = crash_report_for(path, folder)
    if crash:
        with open(crash, "r", encoding="utf-8", errors="replace") as f:
            parts += ["", "Crash report:", "````", f.read(CRASH_CHARS).strip(), "````"]
    parts += ["", "Log (last part):", "````", text.strip(), "````"]
    body = reporter.scrub("\n".join(parts))
    return reporter.scrub(title), body[:reporter.MAX_BODY], fp


def run(number):
    """Sends log number N. Returns the exit code of the command."""
    if os.environ.get("MCL_NO_REPORT"):
        print("Sending is turned off because MCL_NO_REPORT is set.")
        return 1
    logs = find_logs()
    if number < 1 or number > len(logs):
        print("Could not send: log %d does not exist (%d log%s found, 1 is the latest)."
              % (number, len(logs), "" if len(logs) == 1 else "s"))
        return 1
    path, name, folder = logs[number - 1]
    try:
        title, body, fp = build(number, path, name, folder)
    except (OSError, EOFError) as e:
        print("Could not read log %d: %s" % (number, e))
        return 1
    print("Sending log %d as a public GitHub issue: %s" % (number, path))
    try:
        url = reporter.submit(title, body, fp, comment=False)
    except Exception as e:
        saved = reporter.save_local(title, body, fp)
        print("Could not send: %s" % reporter.scrub(e))
        print("A copy is saved at: %s" % saved)
        return 1
    print("Sent: %s" % url)
    return 0
