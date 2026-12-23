import unittest
from unittest import mock

from mcl_launcher import rust, tui


class TestRustPicker(unittest.TestCase):
    def pick(self, releases, choice):
        with mock.patch.object(tui, "clear_screen"), \
                mock.patch.object(rust, "available_releases", return_value=releases), \
                mock.patch.object(rust, "minecraft_version_of", return_value="26.3"), \
                mock.patch.object(tui, "run_version_picker", side_effect=lambda _, labels: labels[choice]) as picker:
            return picker, tui.pick_rust_version()

    def test_release_is_listed_by_minecraft_version(self):
        picker, result = self.pick([{"tag": "nightly-b", "name": "Nightly", "date": "2026-12-20"}], 0)
        self.assertEqual(picker.call_args[0][1], ["26.3"])
        self.assertEqual(result, "rust:nightly-b")

    def test_releases_sharing_a_version_stay_apart(self):
        releases = [{"tag": "nightly-b", "date": "2026-12-20"}, {"tag": "nightly-a", "date": "2026-12-19"}]
        picker, result = self.pick(releases, 1)
        self.assertEqual(picker.call_args[0][1], ["26.3", "26.3 (2026-12-19)"])
        self.assertEqual(result, "rust:nightly-a")


if __name__ == "__main__":
    unittest.main()
