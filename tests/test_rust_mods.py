import os
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mcl_launcher import rust_mods


class ModsFolderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = os.path.join(tmp.name, "instance")
        self.user = os.path.join(tmp.name, "user")
        patch = mock.patch.dict(os.environ, {"HOME": self.user, "USERPROFILE": self.user})
        patch.start()
        self.addCleanup(patch.stop)
        self.mods = rust_mods.mods_folder(self.home)
        self.version = None
        self.builds = []
        self.resets = 0

    def add(self, name, files):
        with zipfile.ZipFile(os.path.join(self.mods, name), "w") as z:
            for path, text in files.items():
                z.writestr(path, text)

    def build(self, folder):
        self.builds.append(sorted(os.listdir(folder)))
        self.version = f"native-{len(self.builds)}"

    def reset(self):
        self.resets += 1
        self.version = None

    def sync(self):
        rust_mods.sync(self.home, "tag", lambda: self.version, self.build, self.reset)

    def mod(self, mod_id, root="mod/"):
        return {root + "horizon-mod.toml": f'id = "{mod_id}"\n', root + "src/lib.rs": "",
                "data/authkey.txt": "key", "install.py": ""}

    def test_add_change_remove(self):
        self.add("a.zip", self.mod("alpha"))
        self.sync()
        self.sync()
        self.assertEqual(self.builds, [["alpha"]])
        with open(os.path.join(self.user, ".alpha-horizon", "authkey.txt")) as f:
            self.assertEqual(f.read(), "key")
        self.add("b.zip", self.mod("beta", root=""))
        self.sync()
        self.assertEqual(self.builds[-1], ["alpha", "beta"])
        os.remove(os.path.join(self.mods, "a.zip"))
        self.sync()
        self.assertEqual(self.builds[-1], ["beta"])
        os.remove(os.path.join(self.mods, "b.zip"))
        self.sync()
        self.assertEqual((self.version, self.resets), (None, 1))

    def test_empty_folder_leaves_other_builds_alone(self):
        self.version = "native-by-hand"
        self.sync()
        self.assertEqual((self.version, self.resets, self.builds), ("native-by-hand", 0, []))

    def test_bad_zips_are_refused(self):
        for files in ({"readme.txt": ""}, {"horizon-mod.toml": 'id = "x"\n', "../escape": ""}):
            self.add("bad.zip", files)
            with self.assertRaises(rust_mods.ModError):
                self.sync()
        self.assertEqual(self.builds, [])

    def test_failed_build_is_tried_again(self):
        self.add("a.zip", self.mod("alpha"))
        with self.assertRaises(RuntimeError):
            rust_mods.sync(self.home, "tag", lambda: None, mock.Mock(side_effect=RuntimeError), self.reset)
        self.sync()
        self.assertEqual(self.builds, [["alpha"]])


if __name__ == "__main__":
    unittest.main()
