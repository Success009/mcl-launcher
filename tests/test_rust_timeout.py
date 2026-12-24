import json
import os
import tempfile
import subprocess
import unittest
from unittest import mock

from mcl_launcher import rust


class RustTimeoutTest(unittest.TestCase):
    def test_silent_launcher_does_not_hang_the_menu(self):
        with mock.patch.object(rust, "find_launcher", return_value="horizon-atlas"), \
                mock.patch.object(rust.subprocess, "run", side_effect=subprocess.TimeoutExpired("x", 10)) as run:
            self.assertIsNone(rust.installed_tags())
        self.assertEqual(run.call_args.kwargs["timeout"], 10)


if __name__ == "__main__":
    unittest.main()


class ModBuildTest(unittest.TestCase):
    def test_menu_and_play_read_the_disk_not_the_launcher(self):
        with tempfile.TemporaryDirectory() as data:
            release = os.path.join(data, "versions", "nightly-x")
            item = {"version": "rust:nightly-x", "horizon": "mcl-x", "release_dir": release}
            self.assertFalse(rust.is_installed(item))
            os.makedirs(release)
            self.assertTrue(rust.is_installed(item))
            with mock.patch.object(rust, "ensure_launcher", return_value="atlas"), \
                    mock.patch.object(rust.subprocess, "run", side_effect=AssertionError("launcher asked")):
                self.assertEqual(rust.play_command(item)[3], "nightly-x")
                with open(os.path.join(data, "instances.json"), "w") as f:
                    json.dump({"instances": {"mcl-x": {"version": "native-abc"}}}, f)
                self.assertEqual(rust.play_command(item)[3], "native-abc")
