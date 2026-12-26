import hashlib
import io
import os
import sys
import tarfile
import tempfile
import unittest
import zipfile
from unittest import mock

from mcl_launcher import rust


def archive(asset):
    top = asset.replace(".tar.gz", "").replace(".zip", "")
    out = io.BytesIO()
    if asset.endswith(".zip"):
        with zipfile.ZipFile(out, "w") as z:
            z.writestr(top + "/horizon-client", "game")
    else:
        with tarfile.open(fileobj=out, mode="w:gz") as t:
            info = tarfile.TarInfo(top + "/horizon-client")
            info.size = 4
            t.addfile(info, io.BytesIO(b"game"))
    return out.getvalue()


@unittest.skipUnless(rust._kept_asset(), "no kept build for this computer")
class KeptReleaseTest(unittest.TestCase):
    def test_it_is_offered_beside_the_newer_releases(self):
        listed = [{"tag": "new", "available_here": True}, {"tag": rust.KEPT_TAG, "available_here": False}]
        with mock.patch.object(rust, "_json", return_value=listed):
            self.assertEqual([r["tag"] for r in rust.available_releases()], ["new", rust.KEPT_TAG])

    def install(self, data, expected):
        asset = rust._kept_asset()

        def download(url, path):
            with open(path, "wb") as f:
                f.write(data)
            return hashlib.sha256(data).hexdigest()

        with tempfile.TemporaryDirectory() as home, \
                mock.patch.dict(os.environ, {"HORIZON_LAUNCHER_HOME": home}), \
                mock.patch.dict(rust.KEPT_SHA256, {asset: expected}), \
                mock.patch.object(rust, "ensure_launcher"), \
                mock.patch.object(rust, "installed_tags", return_value=[rust.KEPT_TAG]), \
                mock.patch.object(rust, "_download", side_effect=download):
            try:
                rust._install_kept()
            finally:
                versions = os.path.join(home, "versions")
                self.found = sorted(
                    os.path.relpath(os.path.join(d, n), versions).replace(os.sep, "/")
                    for d, _, names in os.walk(versions) for n in names)

    def test_install_unpacks_and_marks_the_version(self):
        data = archive(rust._kept_asset())
        self.install(data, hashlib.sha256(data).hexdigest())
        self.assertEqual(self.found, [rust.KEPT_TAG + "/.installed", rust.KEPT_TAG + "/horizon-client"])

    def test_a_wrong_checksum_installs_nothing(self):
        with self.assertRaises(rust.RustError):
            self.install(archive(rust._kept_asset()), "0" * 64)
        self.assertEqual(self.found, [])


if __name__ == "__main__":
    unittest.main()
