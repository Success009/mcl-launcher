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


def run_with_restart(cmd, env, restart_file, runner=subprocess.run, max_restarts=MAX_RESTARTS):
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
        runs += 1
        if not wanted or runs > max_restarts:
            return runs


def main():
    if len(sys.argv) != 3:
        return 2
    run_with_restart(json.loads(sys.argv[2]), os.environ.copy(), sys.argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
