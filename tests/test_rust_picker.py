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

    def test_no_version_is_made_up_when_the_notes_name_none(self):
        releases = [{"tag": "nightly-b", "name": "Nightly 2026-12-25 · 0342a42", "date": "2026-12-25"}]
        with mock.patch.object(rust, "_query", return_value=releases[0]["name"]):
            self.assertIsNone(rust.minecraft_version_of("nightly-b"))
        with mock.patch.object(tui, "clear_screen"), \
                mock.patch.object(rust, "available_releases", return_value=releases), \
                mock.patch.object(rust, "minecraft_version_of", return_value=None), \
                mock.patch.object(tui, "run_version_picker", side_effect=lambda _, labels: labels[0]) as picker:
            self.assertEqual(tui.pick_rust_version(), "rust:nightly-b")
        self.assertEqual(picker.call_args[0][1], ["Nightly 2026-12-25"])

    def test_the_version_is_read_from_the_releases_source(self):
        with mock.patch.object(rust, "_fetch", return_value=b'pub const VERSION_ID: &str = "26.4.1";') as fetch:
            self.assertEqual(rust.minecraft_version_of("nightly-2026-12-25-0342a42"), "26.4.1")
        self.assertIn("/0342a42/", fetch.call_args[0][0])
        with mock.patch.object(rust, "_fetch", side_effect=OSError), \
                mock.patch.object(rust, "_query", return_value=""):
            self.assertIsNone(rust.minecraft_version_of("nightly-2026-12-25-0342a42"))

    def test_releases_sharing_a_version_stay_apart(self):
        releases = [{"tag": "nightly-b", "date": "2026-12-20"}, {"tag": "nightly-a", "date": "2026-12-19"}]
        picker, result = self.pick(releases, 1)
        self.assertEqual(picker.call_args[0][1], ["26.3", "26.3 (2026-12-19)"])
        self.assertEqual(result, "rust:nightly-a")


if __name__ == "__main__":
    unittest.main()
