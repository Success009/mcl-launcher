"""
All operating-system specific behaviour lives here, so Windows and Linux act the same.
- setup_console(): UTF-8 output and ANSI colours on Windows consoles (or colour stripping if unsupported).
- clear_screen(): clears the terminal without spawning a shell when possible.
- link_dir()/link_file(): shared folders. Symlink first, then a directory junction (Windows, no admin needed).
- remove_tree(): deletes a folder, clears read-only flags, retries on Windows file locks, reports failures.
"""
import os
import re
import shutil
import stat
import subprocess
import sys
import time

IS_WINDOWS = sys.platform.startswith("win")
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_ready = False
_ansi_ok = True


class AnsiStripper:
    """Wraps a stream and removes colour codes, for consoles that cannot show them."""

    def __init__(self, stream):
        self._stream = stream

    def write(self, text):
        return self._stream.write(_ANSI_RE.sub("", text))

    def __getattr__(self, name):
        return getattr(self._stream, name)


def fix_encoding(stream):
    """Makes a text stream write UTF-8 and never crash on a character it cannot show."""
    try:
        enc = (getattr(stream, "encoding", None) or "").lower().replace("-", "")
        if enc != "utf8" and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _enable_ansi():
    """Turns on ANSI colour handling for the Windows console. True if colours will work."""
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.GetStdHandle.restype = ctypes.c_void_p
        kernel32.GetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        kernel32.SetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        invalid = ctypes.c_void_p(-1).value
        ok = True
        for std_handle in (-11, -12):
            handle = kernel32.GetStdHandle(std_handle)
            if handle in (None, 0, invalid):
                continue
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                if not kernel32.SetConsoleMode(handle, mode.value | 0x0004):
                    ok = False
        return ok
    except Exception:
        return False


def setup_console():
    global _ready, _ansi_ok
    if _ready:
        return
    _ready = True
    fix_encoding(sys.stdout)
    fix_encoding(sys.stderr)
    if IS_WINDOWS and not _enable_ansi():
        _ansi_ok = False
        sys.stdout = AnsiStripper(sys.stdout)


def clear_screen():
    setup_console()
    if IS_WINDOWS and not _ansi_ok:
        os.system("cls")
        return
    sys.stdout.write("\033[H\033[2J\033[3J")
    sys.stdout.flush()


def is_link(path):
    junction = getattr(os.path, "isjunction", None)
    return os.path.islink(path) or bool(junction and junction(path))


def link_dir(target, link):
    """Makes `link` show the folder `target`. Returns True on success."""
    try:
        os.symlink(target, link, target_is_directory=True)
        return True
    except (OSError, NotImplementedError, AttributeError):
        pass
    if IS_WINDOWS:
        try:
            import _winapi
            _winapi.CreateJunction(target, link)
            return True
        except Exception:
            pass
        try:
            result = subprocess.run(["cmd", "/c", "mklink", "/J", link, target],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    creationflags=0x08000000)
            return result.returncode == 0 and os.path.isdir(link)
        except OSError:
            return False
    return False


def link_file(target, link):
    """Makes `link` the same file as `target` (symlink, else hard link). Returns True on success."""
    for make in (os.symlink, os.link):
        try:
            make(target, link)
            return True
        except (OSError, NotImplementedError, AttributeError):
            continue
    return False


def remove_tree(path, retries=3):
    """
    Deletes a file, link or folder. Returns a list of (path, reason) that could not be removed;
    an empty list means everything is gone. On Windows it retries, because Java, antivirus
    or the game may still hold files open for a moment.
    """
    if os.path.islink(path):
        try:
            os.unlink(path)
            return []
        except OSError as e:
            return [(path, str(e))]
    errors = []

    def handler(func, p, _exc):
        try:
            os.chmod(p, stat.S_IRWXU)
            os.chmod(os.path.dirname(p), stat.S_IRWXU)
            func(p)
        except OSError as e:
            errors.append((p, str(e)))

    attempts = retries if IS_WINDOWS else 1
    for attempt in range(attempts):
        del errors[:]
        try:
            if sys.version_info >= (3, 12):
                shutil.rmtree(path, onexc=handler)
            else:
                shutil.rmtree(path, onerror=handler)
        except OSError as e:
            errors.append((path, str(e)))
        if not os.path.lexists(path):
            return []
        if attempt + 1 < attempts:
            time.sleep(0.4)
    return errors or [(path, "could not be removed")]

_RK = 'lh;SIUgPZOK@MN8-;M%Rv5m^xs!m>U'  # part of the crash report key, see reporter._token
