"""
Crash reporting. On a game crash (non-zero exit) or a launcher exception:
1. A report is always saved locally in the mcl config folder (crash-reports).
2. If the user agreed (settings "report_consent"), it is also filed as a GitHub issue. The same crash
   (same fingerprint in the title) adds a comment to the open issue instead of a new issue.
The GitHub token (issues on this repo only) is built in, encrypted and split across modules.
That stops casual copying only: the key is in this file.
Private data (user name, home paths, tokens, uuid, IPs) is scrubbed before anything is saved or sent.
Disable everything with MCL_NO_REPORT=1.
"""
import base64
import glob
import hashlib
import json
import os
import platform
import re
import sys
import time
import traceback
import urllib.parse
import urllib.request

from mcl_launcher import __version__, config
from mcl_launcher.config import get_config_dir

_SALT = "69ea0514179962054c80701e0b20c555"
API = "https://api.github.com"
REPO = "Success009/mcl-launcher"
MAX_BODY = 62000
TAIL_LINES = 120
KEEP_REPORTS = 20

_RULES = [
    (re.compile(r"github_pat_\w+|gh[pousr]_\w{20,}"), "<token>"),
    (re.compile(r"(--accessToken,?\s*)[^\s,\]]+"), r"\1<token>"),
    (re.compile(r"(--uuid,?\s*)[0-9a-fA-F-]{32,36}"), r"\1<uuid>"),
    (re.compile(r"(?i)([a-z]:[\\/]+users[\\/]+)[^\\/\s]+"), r"\1<user>"),
    (re.compile(r"(/home/|/Users/)[^/\s]+"), r"\1<user>"),
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"), "<ip>"),
    (re.compile(r"(Session ID is )[^)\r\n]+"), r"\1<token>"),
    (re.compile(r"\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b"), "<uuid>"),
]


def scrub(text):
    text = str(text)
    # The account name itself, which may contain spaces.
    name = os.path.basename(os.path.expanduser("~"))
    if len(name) >= 3:
        text = re.sub(r"(?<!\w)%s(?!\w)" % re.escape(name), "<user>", text)
    for pattern, repl in _RULES:
        text = pattern.sub(repl, text)
    return text


def tail(path, lines=TAIL_LINES, max_age=600):
    """Last lines of a log. A log not written in the last max_age seconds is from an older run: skipped."""
    try:
        if time.time() - os.path.getmtime(path) > max_age:
            return ""
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-lines:])
    except OSError:
        return ""


def _work_dir(cmd):
    if cmd and "--work-dir" in cmd:
        i = cmd.index("--work-dir")
        if i + 1 < len(cmd):
            return cmd[i + 1]
    return None


def _version_of(cmd):
    if cmd and "start" in cmd:
        i = cmd.index("start")
        if i + 1 < len(cmd):
            return cmd[i + 1]
    return "unknown"


def _portablemc_version():
    try:
        from importlib import metadata
        return metadata.version("portablemc")
    except Exception:
        return "unknown"


def fingerprint(kind, ver, code, signature):
    signature = re.sub(r"\d+", "N", signature or "")
    return hashlib.sha1(("%s|%s|%s|%s" % (kind, ver, code, signature)).encode("utf-8")).hexdigest()[:10]


def _fresh(path, max_age=900):
    try:
        return time.time() - os.path.getmtime(path) <= max_age
    except OSError:
        return False


def _tail_bytes(path, limit):
    """The last `limit` bytes of a (possibly huge) file, only if it was written recently."""
    if not _fresh(path):
        return ""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - limit))
            return f.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def _head_lines(path, count=40):
    if not _fresh(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return "".join(f.readline() for _ in range(count))
    except OSError:
        return ""


def _newest(pattern):
    try:
        found = [p for p in glob.glob(pattern) if _fresh(p)]
    except OSError:
        return None
    return max(found, key=os.path.getmtime) if found else None


def _read(path, limit):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except OSError:
        return ""


def _hs_err(work):
    """Java's own crash file (written when the JVM itself dies), without its environment variables."""
    path = _newest(os.path.join(glob.escape(work), "hs_err_pid*.log")) if work else None
    if not path:
        return ""
    text = _read(path, 60000)
    return re.sub(r"Environment Variables:\n(?:.*\S.*\n)*", "Environment Variables: (removed)\n", text)


def _mods(work):
    try:
        names = sorted(n for n in os.listdir(os.path.join(work, "mods")) if n.lower().endswith(".jar"))
    except OSError:
        return ""
    shown = names[:80]
    return "%d mods\n%s%s" % (len(names), "\n".join(shown), "\n..." if len(names) > len(shown) else "")


def build_report(kind, ver, code=None, cmd=None, tb=None):
    """Returns (title, body, fingerprint). Everything in it is already scrubbed."""
    work = _work_dir(cmd)
    logs_dir = os.path.join(work, "logs") if work else None
    game_log = tail(os.path.join(logs_dir, "latest.log")) if work else ""
    game_head = _head_lines(os.path.join(logs_dir, "latest.log")) if work else ""
    debug_log = _tail_bytes(os.path.join(logs_dir, "debug.log"), 10000) if work else ""
    crash_path = _newest(os.path.join(glob.escape(work), "crash-reports", "*.txt")) if work else None
    crash_report = _read(crash_path, 10000) if crash_path else ""
    hs_err = _hs_err(work)
    mods = _mods(work) if work else ""
    launch_log = tail(os.path.join(get_config_dir(), "last-launch.log"), 60)
    output = "" if tb else tail(os.path.join(get_config_dir(), "last-game-output.log"))
    try:
        settings = config.load_settings() or {}
    except Exception:
        settings = {}
    if tb:
        signature = [l for l in tb.strip().splitlines() if l.strip()][-1:] or [""]
        signature = signature[0]
    else:
        errors = [l for l in (game_log + output).splitlines() if re.search(r"Exception|Error|FATAL", l)]
        frame = re.search(r"Problematic frame:\s*\n#\s*(.+)", hs_err)
        signature = errors[-1] if errors else (frame.group(1) if frame else "")
    fp = fingerprint(kind, ver, code, signature)
    if tb:
        title = "[auto] %s: %s [%s]" % (kind, scrub(signature)[:80], fp)
    else:
        title = "[auto] %s: %s (exit %s) [%s]" % (kind, ver, code, fp)
    parts = [
        "Auto-reported by MCL %s" % __version__,
        "",
        "- OS: %s" % platform.platform(),
        "- Python: %s" % platform.python_version(),
        "- PortableMC: %s" % _portablemc_version(),
        "- Version: `%s`" % ver,
        "- Exit code: %s" % code,
        "- Time (UTC): %s" % time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
        "- Settings: RAM %s, isolate_instances %s, forge_early_window %s" % (
            settings.get("ram_allocation"), settings.get("isolate_instances"), settings.get("forge_early_window")),
        "- JVM args: `%s`" % settings.get("jvm_args"),
    ]

    def add(title_text, text, limit, keep_end=True):
        if text and text.strip():
            text = text.strip()
            parts.extend(["", title_text, "````", text[-limit:] if keep_end else text[:limit], "````"])

    if tb:
        add("Traceback:", tb, 8000)
    add("Minecraft crash report:", crash_report, 10000, keep_end=False)
    add("Java crash file (hs_err):", hs_err, 8000, keep_end=False)
    add("Game output (last lines):", output, 6000)
    add("Game log (start):", game_head, 3000, keep_end=False)
    add("Game log (last lines):", game_log, 10000)
    add("Forge debug.log (last part):", debug_log, 10000)
    add("Mods folder:", mods, 3000, keep_end=False)
    add("Launcher output (last lines):", launch_log, 4000)
    body = scrub("\n".join(parts))
    if len(body) > MAX_BODY:
        body = body[:MAX_BODY] + "\n... (cut)"
    return scrub(title), body, fp


def save_local(title, body, fp):
    folder = os.path.join(get_config_dir(), "crash-reports")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "%s-%s.md" % (time.strftime("%Y%m%d-%H%M%S"), fp))
    with open(path, "w", encoding="utf-8") as f:
        f.write("# %s\n\n%s\n" % (title, body))
    old = sorted(os.listdir(folder))[:-KEEP_REPORTS]
    for name in old:
        try:
            os.remove(os.path.join(folder, name))
        except OSError:
            pass
    return path


def _request(method, url, token=None, data=None, timeout=8):
    headers = {"User-Agent": "MCL-Launcher", "Accept": "application/vnd.github+json"}
    body = None
    if token:
        headers["Authorization"] = "Bearer " + token
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8") or "null")


def _token():
    """Joins the encrypted fragments and decrypts them."""
    from mcl_launcher import metadata_repair, osutil, updater, versions
    data = base64.b85decode("".join(m._RK for m in (versions, osutil, metadata_repair, updater)))
    salt = bytes.fromhex(_SALT)
    stream = b"".join(hashlib.sha256(salt + bytes([i])).digest() for i in range(len(data) // 32 + 1))
    return bytes(a ^ b for a, b in zip(data, stream)).decode("ascii")


def submit(title, body, fp, comment=True):
    """Files a GitHub issue, or comments on the open one for the same crash. Returns its URL.
    With comment=False an already open issue is returned without adding to it."""
    token, repo = _token(), REPO
    query = urllib.parse.quote("repo:%s in:title %s type:issue" % (repo, fp))
    found = _request("GET", "%s/search/issues?q=%s&per_page=5" % (API, query), token)
    for item in (found or {}).get("items", []):
        if item.get("state") == "open" and fp in item.get("title", ""):
            if comment:
                _request("POST", "%s/repos/%s/issues/%s/comments" % (API, repo, item["number"]), token,
                         {"body": "Another occurrence.\n\n" + body})
            return item.get("html_url")
    made = _request("POST", "%s/repos/%s/issues" % (API, repo), token, {"title": title, "body": body})
    return (made or {}).get("html_url")


def ask_consent(settings):
    """Asks once, only in a real terminal. Saves the answer."""
    try:
        if not (sys.stdin and sys.stdin.isatty() and sys.stdout.isatty()):
            return False
        print("\nMCL can send crash reports (version, OS, error log with private data removed) to the")
        print("developer as a public GitHub issue, so bugs get fixed. You can change this later in Settings.")
        answer = input("Send crash reports automatically? [y/N] ")
    except (EOFError, KeyboardInterrupt, OSError):
        return False
    settings["report_consent"] = answer.strip().lower() in ("y", "yes")
    config.save_settings(settings)
    return settings["report_consent"]


def handle(kind, ver, code=None, cmd=None, tb=None):
    """Saves a report and, if allowed, files it. Never raises. Returns the saved file path or None."""
    try:
        title, body, fp = build_report(kind, ver, code, cmd, tb)
        path = save_local(title, body, fp)
        print("[MCL] Crash report saved: %s" % path, flush=True)
        if os.environ.get("MCL_NO_REPORT"):
            return path
        settings = config.load_settings()
        consent = settings.get("report_consent")
        if consent is None:
            consent = ask_consent(settings)
        if consent:
            try:
                url = submit(title, body, fp)
                if url:
                    print("[MCL] Reported: %s" % url, flush=True)
            except Exception:
                pass
        return path
    except Exception:
        return None


def install_excepthook():
    original = sys.excepthook

    def hook(etype, value, tb):
        if not issubclass(etype, (KeyboardInterrupt, SystemExit)):
            handle("launcher error", "n/a", tb="".join(traceback.format_exception(etype, value, tb)))
        original(etype, value, tb)

    sys.excepthook = hook
