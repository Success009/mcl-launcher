import io
import sys
import tempfile
import unittest
from unittest import mock


class TestNonTty(unittest.TestCase):
    def test_no_args_without_a_terminal_reports_cleanly(self):
        import mcl_launcher.cli as cli

        with tempfile.TemporaryDirectory() as tmp:
            stderr = io.StringIO()
            with mock.patch.object(sys, "argv", ["mcl"]), \
                 mock.patch.object(sys, "stdin", io.StringIO()), \
                 mock.patch("sys.stderr", stderr), \
                 mock.patch("mcl_launcher.osutil.setup_console"), \
                 mock.patch("mcl_launcher.reporter.install_excepthook"), \
                 mock.patch.object(cli, "get_minecraft_dir", return_value=tmp), \
                 mock.patch.object(cli.config, "load_settings", return_value={}), \
                 mock.patch("mcl_launcher.updater.auto_update"):
                rc = cli.main()
            self.assertEqual(rc, 1)
            self.assertIn("terminal", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
