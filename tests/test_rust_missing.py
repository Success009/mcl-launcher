import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcl_launcher import rust

HORIZON_MESSAGE = """error: Minecraft 26.4.1 was not found. Horizon looked in:
  /home/abhishek/.minecraft (no Minecraft 26.4.1 client jar)
To fix it:
  * Play 26.4.1 once in the official Minecraft launcher
"""


def failing(output):
    error = rust.RustError("horizon-atlas prepare failed (exit code 1).")
    error.output = output
    return error


def test_the_missing_version_is_read_from_horizons_message():
    assert rust.missing_minecraft(HORIZON_MESSAGE) == "26.4.1"
    assert rust.missing_minecraft("error: something else") is None
    assert rust.missing_minecraft(None) is None


def test_the_version_horizon_names_is_downloaded_even_when_the_notes_say_another(tmp_path):
    # The player already has 26.3 (what the patch notes fall back to), but Horizon wants 26.4.1.
    (tmp_path / "versions" / "26.3").mkdir(parents=True)
    (tmp_path / "versions" / "26.3" / "26.3.jar").write_bytes(b"x")
    calls = []

    def stream(*args):
        calls.append(args)
        if len(calls) == 1:
            raise failing(HORIZON_MESSAGE)
        return "prepared"

    with mock.patch.object(rust, "_stream", side_effect=stream), \
            mock.patch.object(rust, "minecraft_version_of", return_value="26.3"), \
            mock.patch.object(rust.subprocess, "run") as run:
        assert rust._stream_prepare("nightly-x", str(tmp_path)) == "prepared"
    command = run.call_args[0][0]
    assert command[-3:] == ["start", "26.4.1", "--dry"]
    assert len(calls) == 2


def test_it_gives_up_instead_of_looping_when_the_download_does_not_help(tmp_path):
    with mock.patch.object(rust, "_stream", side_effect=lambda *a: (_ for _ in ()).throw(failing(HORIZON_MESSAGE))), \
            mock.patch.object(rust, "minecraft_version_of", return_value="26.3"), \
            mock.patch.object(rust.subprocess, "run") as run:
        try:
            rust._stream_prepare("nightly-x", str(tmp_path))
            raised = False
        except rust.RustError:
            raised = True
    assert raised and run.call_count == 1


def test_an_error_without_a_missing_version_falls_back_to_the_notes(tmp_path):
    calls = []

    def stream(*args):
        calls.append(args)
        if len(calls) == 1:
            raise failing("error: no client jar")
        return "ok"

    with mock.patch.object(rust, "_stream", side_effect=stream), \
            mock.patch.object(rust, "minecraft_version_of", return_value="26.3"), \
            mock.patch.object(rust.subprocess, "run") as run:
        assert rust._stream_prepare("nightly-x", str(tmp_path)) == "ok"
    assert run.call_args[0][0][-2:] == ["26.3", "--dry"]
