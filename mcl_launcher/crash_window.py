"""
Windows: shows a crash to the user instead of letting it vanish.
- open_window(): after a background launch crashes, opens a new console with the full launch log.
- wait_for_user(): after a foreground (debug) launch crashes, keeps the window open for copying.
Run as a script: python crash_window.py <log file> <game folder>
"""
import glob
import os
import subprocess
import sys
import time

CREATE_NEW_CONSOLE = 0x00000010
RECENT = 600  # seconds


def work_dir_of(cmd):
    if cmd and "--work-dir" in cmd:
        i = cmd.index("--work-dir")
        if i + 1 < len(cmd):
            return cmd[i + 1]
    return ""


def open_window(log_path, cmd):
    """Opens the crash window. Windows only. Never raises."""
    if os.name != "nt":
        return None
    try:
        return subprocess.Popen(
            [sys.executable, os.path.abspath(__file__), log_path, work_dir_of(cmd)],
            creationflags=CREATE_NEW_CONSOLE)
    except OSError:
        return None


def wait_for_user():
    """Keeps a Windows console open until the user presses Enter."""
    if os.name != "nt" or not (sys.stdin and sys.stdin.isatty()):
        return
    try:
        input("\nThe game crashed. Copy what you need from above, then press Enter to close...")
    except (EOFError, KeyboardInterrupt, OSError):
        pass


def _read(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def render(log_path, work_dir):
    """The text shown in the window: the whole launch log, then Minecraft's own crash report."""
    parts = ["=== MINECRAFT CRASHED - full log ===", "", _read(log_path).rstrip() or "(the log is empty)"]
    if work_dir:
        reports = glob.glob(os.path.join(glob.escape(work_dir), "crash-reports", "*.txt"))
        recent = [r for r in reports if time.time() - os.path.getmtime(r) <= RECENT]
        if recent:
            newest = max(recent, key=os.path.getmtime)
            parts += ["", "=== Crash report: %s ===" % newest, "", _read(newest).rstrip()]
    parts += ["", "Log file: %s" % log_path,
              "To copy: select text with the mouse, then press Enter. To send it to the developer: mcl log"]
    return "\n".join(parts) + "\n"


def main(argv):
    if len(argv) != 2:
        return 2
    # The parent's output goes to the log file, so talk to the new console directly.
    out = open("CONOUT$", "w", encoding="utf-8", errors="replace") if os.name == "nt" else sys.stdout
    keys = open("CONIN$", "r") if os.name == "nt" else sys.stdin
    out.write(render(argv[0], argv[1]))
    out.write("\nPress Enter to close this window...\n")
    out.flush()
    try:
        keys.readline()
    except (KeyboardInterrupt, OSError):
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
