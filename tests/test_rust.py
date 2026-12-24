import hashlib
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from mcl_launcher import rust, versions
from mcl_launcher.cli import get_local_versions
from mcl_launcher.launcher import install_game_version

TAG = "nightly-2026-12-20-c666da0"


def entry(**extra):
    item = {"name": "rust:" + TAG, "version": "rust:" + TAG, "id": "rust_" + TAG}
    item.update(extra)
    return item


class TestRustEdition(unittest.TestCase):
    def test_version_id_and_offline_name(self):
        self.assertTrue(rust.is_rust("rust:" + TAG))
        self.assertFalse(rust.is_rust("fabric:26.3"))
        self.assertEqual(rust.tag_of("rust:" + TAG), TAG)
        self.assertEqual(rust.offline_name("Test User"), "Test_User")
        self.assertEqual(rust.offline_name("a"), "a__")
        self.assertEqual(len(rust.offline_name("x" * 40)), 16)

    def test_install_names_instance_with_rust_in_brackets(self):
        item = entry()
        settings = {"explicitly_installed": [{"name": "26.3 (Rust)", "version": "rust:old"}, item]}
        output = "Prepared Horizon native-client resources: /x/.local/horizon-client/26.3\nDone in 1 s\n"
        with mock.patch.object(rust, "installed_tags", return_value=[TAG]), \
                mock.patch.object(rust, "_stream_prepare", return_value=output), \
                mock.patch.object(rust, "_instance", return_value={"home": "/h"}), \
                mock.patch.object(rust.rust_mods, "mods_folder") as mods_folder, \
                mock.patch.object(rust, "_query"):
            rust.install(item, settings, "/mc")
        mods_folder.assert_called_once_with("/h")
        self.assertEqual(item["name"], "26.3 (Rust) (2)")
        self.assertEqual(item["mc"], "26.3")
        self.assertEqual(item["home"], "/h")

    def test_mod_left_out_of_a_build_is_an_error(self):
        output = "Checking 1 mod\nalpha is switched off here: it has no Cargo.lock file.\n"
        with mock.patch.object(rust, "_stream", return_value=output), \
                mock.patch.object(rust, "ensure_builder", return_value="builder"):
            with self.assertRaisesRegex(rust.RustError, "alpha is switched off"):
                rust._build_mods("/mods", "instance", TAG)

    def test_failed_install_leaves_no_entry(self):
        item = entry()
        settings = {"explicitly_installed": [item]}
        with mock.patch.object(rust, "install", side_effect=rust.RustError("boom")), \
                mock.patch("builtins.input", return_value=""):
            install_game_version(item, settings, "/mc")
        self.assertEqual(settings["explicitly_installed"], [])

    def test_bad_checksum_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(rust, "find_launcher", return_value=None), \
                mock.patch.object(rust, "get_config_dir", return_value=folder), \
                mock.patch.object(rust, "_asset", return_value=("a.tar.gz", "horizon-launcher")), \
                mock.patch.object(rust, "_fetch", side_effect=[(hashlib.sha256(b"good").hexdigest() + "  a.tar.gz\n").encode(), b"bad"]):
            with self.assertRaises(rust.RustError):
                rust.ensure_launcher()
            self.assertEqual(os.listdir(folder), [])

    def test_renamed_rust_instance_stays_listed(self):
        item = entry(name="My world", mc="26.3")
        settings = {"explicitly_installed": [item]}
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(rust, "installed_tags", return_value=[TAG]):
            listed = get_local_versions(folder, settings)
        self.assertEqual([i["name"] for i in listed], ["My world"])

    def test_delete_keeps_release_another_instance_uses(self):
        first, second = entry(name="a", horizon="mcl-a", fetched=True), entry(name="b", horizon="mcl-b")
        settings = {"explicitly_installed": [first, second]}
        with mock.patch.object(rust, "installed_tags", return_value=[TAG]), \
                mock.patch.object(rust, "_instance", return_value={"name": "mcl-a"}), \
                mock.patch.object(rust, "_query") as query:
            self.assertEqual(versions.delete_instance("/mc", settings, first), [])
        query.assert_called_once_with("instance", "delete", "mcl-a")
        self.assertEqual(settings["explicitly_installed"], [second])

    def test_delete_removes_selected_release_mcl_downloaded(self):
        with tempfile.TemporaryDirectory() as folder:
            release = os.path.join(folder, "versions", TAG)
            os.makedirs(release)
            item = entry(fetched=True, release_dir=release)
            refusal = rust.RustError("error: In use by Horizon. Pick another version for it first.")
            with mock.patch.object(rust, "installed_tags", return_value=[TAG]), \
                    mock.patch.object(rust, "_query", side_effect=refusal):
                self.assertEqual(rust.delete({"explicitly_installed": [item]}, item), [])
            self.assertFalse(os.path.exists(release))

    def test_delete_keeps_release_mcl_did_not_download(self):
        item = entry(fetched=False)
        with mock.patch.object(rust, "installed_tags", return_value=[TAG]), \
                mock.patch.object(rust, "_query") as query:
            self.assertEqual(rust.delete({"explicitly_installed": [item]}, item), [])
        query.assert_not_called()

    @mock.patch("mcl_launcher.tui.os.system")
    def test_install_menu_offers_rust_second(self, _system):
        from mcl_launcher import tui
        with mock.patch.object(tui, "read_key", side_effect=["down", "select"]), \
                mock.patch.object(tui, "pick_rust_version", return_value="rust:" + TAG):
            self.assertEqual(tui.run_install_menu({}), "rust:" + TAG)

    @mock.patch("mcl_launcher.tui.os.system")
    def test_install_menu_order_is_fabric_rust_vanilla(self, _system):
        from mcl_launcher import tui
        for keys, expected in ((["select"], "fabric:26.3"), (["down", "down", "select"], "26.3")):
            with mock.patch.object(tui, "read_key", side_effect=keys), \
                    mock.patch.object(tui, "fetch_mojang_releases", return_value=["26.3"]), \
                    mock.patch.object(tui, "run_version_picker", return_value="26.3"):
                self.assertEqual(tui.run_install_menu({}), expected)


if __name__ == "__main__":
    unittest.main()
