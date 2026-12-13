"""
Purpose: restart the game when the Play Together mod asks for it after an update.
The launcher gives the game an environment variable PT_RESTART_FILE (a path in the temp folder).
The mod writes that file and closes the game. When the game has exited and the file exists, we start
the same command again. No file means a normal exit or a crash, so nothing is restarted.
Works on Windows, Linux and Mac. Run as a script, it is the detached watcher used by background mode.
"""
import json
import os
import subprocess
import sys
import tempfile
import time

MAX_RESTARTS = 5


def new_restart_file():
    name = "pt-restart-%d-%d.flag" % (os.getpid(), int(time.time() * 1000))
    return os.path.join(tempfile.gettempdir(), name)


def detach_kwargs():
    """Popen options that keep the watcher alive after the terminal closes."""
    if os.name == "nt":
        # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP. DETACHED_PROCESS would make the
        # child python open a visible console window.
        return {"creationflags": 0x08000000 | 0x00000200}
    return {"start_new_session": True}


def watcher_command(cmd, restart_file):
    return [sys.executable, os.path.abspath(__file__), restart_file, json.dumps(cmd)]


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def report_exit(code, cmd):
    """Called when the game ends with an error code. Files a crash report (never raises)."""
    try:
        parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if parent not in sys.path:
            sys.path.insert(0, parent)
        from mcl_launcher import reporter
        reporter.handle("game crash", reporter._version_of(cmd), code, cmd)
    except Exception:
        pass


def crash_in_foreground(code, cmd):
    """A debug launch crashed: report it, then keep the window open."""
    report_exit(code, cmd)
    from mcl_launcher.crash_window import wait_for_user
    wait_for_user()


def crash_in_background(code, cmd):
    """A normal launch crashed: there is no window, so report it and open one."""
    report_exit(code, cmd)
    try:
        from mcl_launcher.config import get_config_dir
        from mcl_launcher.crash_window import open_window
        sys.stdout.flush()
        open_window(os.path.join(get_config_dir(), "last-launch.log"), cmd)
    except Exception:
        pass


def run_with_restart(cmd, env, restart_file, runner=subprocess.run, max_restarts=MAX_RESTARTS, on_exit=None):
    """Runs the game. Runs it again while the restart file exists after it exits. Returns how many runs."""
    runs = 0
    while True:
        _remove(restart_file)
        result = runner(cmd, env=env)
        code = getattr(result, "returncode", None)
        if code is not None:
            print("[MCL] game process exited with code %s" % code, flush=True)
        wanted = os.path.exists(restart_file)
        _remove(restart_file)
        if on_exit and not wanted and code not in (None, 0, 130, 143, -2, -15):
            on_exit(code, cmd)
        runs += 1
        if not wanted or runs > max_restarts:
            return runs


def main():
    if len(sys.argv) != 3:
        return 2
    run_with_restart(json.loads(sys.argv[2]), os.environ.copy(), sys.argv[1], on_exit=crash_in_background)
    return 0


if __name__ == "__main__":
    sys.exit(main())
