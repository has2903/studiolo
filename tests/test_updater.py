"""Aggiornamenti: confronto delle versioni, scelta del pacchetto, copia del codice senza toccare data/."""
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import fakes  # noqa: F401
import updater as U


def fake(rel):
    class R(io.BytesIO):
        headers = {}
        def __enter__(self): return self
        def __exit__(self, *a): pass
    return lambda url, timeout=8: R(json.dumps(rel).encode())


REL = {"tag_name": "v9.0.0", "html_url": "https://x/rel", "body": "novità", "zipball_url": "https://x/zip",
       "assets": [{"name": "Studiolo-windows.zip", "browser_download_url": "https://x/w.zip", "size": 100},
                  {"name": "Studiolo-macos-apple.dmg", "browser_download_url": "https://x/a.dmg", "size": 200},
                  {"name": "Studiolo-macos-intel.dmg", "browser_download_url": "https://x/i.dmg", "size": 300}]}


class UpdaterTest(unittest.TestCase):
    def test_versions(self):
        self.assertTrue(U.newer("v0.10.0", "0.9.9"))
        self.assertFalse(U.newer("v0.2.0", "0.2.0"))
        self.assertFalse(U.newer("0.1.9", "0.2.0"))
        self.assertEqual(U.parse("v1.2"), (1, 2, 0))

    def test_no_update_when_same(self):
        self.assertIsNone(U.check("/x", False, fetch=fake(dict(REL, tag_name="v" + U.VERSION))))
        self.assertIsNone(U.check("/x", False, fetch=fake(dict(REL, prerelease=True))))

    def test_assets_per_system(self):
        with mock.patch.object(U, "WINDOWS", True), mock.patch.object(U, "MAC", False):
            i = U.check("/x", True, fetch=fake(REL))
        self.assertEqual((i["method"], i["download"], i["size"]), ("zip", "https://x/w.zip", 100))
        with mock.patch.object(U, "WINDOWS", False), mock.patch.object(U, "MAC", True), \
             mock.patch("platform.machine", return_value="arm64"):
            i = U.check("/x", True, fetch=fake(REL))
        self.assertEqual((i["method"], i["download"]), ("dmg", "https://x/a.dmg"))
        with mock.patch.object(U, "WINDOWS", True), mock.patch.object(U, "MAC", False):
            i = U.check("/x", True, fetch=fake(dict(REL, assets=[])))
        self.assertEqual(i["method"], "")                     # niente pacchetto: solo la pagina della release

    def test_source_zip_keeps_data(self):
        root = Path(tempfile.mkdtemp())
        (root / "data").mkdir()
        (root / "data" / "settings.json").write_text("mio")
        (root / "studiolo.py").write_text("vecchio")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("has2903-studiolo-abc/studiolo.py", "nuovo")
            z.writestr("has2903-studiolo-abc/web/app.js", "js")
            z.writestr("has2903-studiolo-abc/data/settings.json", "sovrascritto")

        def dl(url, dest, progress, stop):
            Path(dest).write_bytes(buf.getvalue())
        with mock.patch.object(U, "download", dl), mock.patch.object(U, "_spawn_after_exit") as sp:
            U.prepare({"method": "source", "download": "https://x/zip"}, root, False, lambda d, t: None, lambda: False)
        self.assertEqual((root / "studiolo.py").read_text(), "nuovo")
        self.assertEqual((root / "web" / "app.js").read_text(), "js")
        self.assertEqual((root / "data" / "settings.json").read_text(), "mio")
        sp.assert_called_once()                               # e poi si riapre

    def test_git_refuses_local_changes(self):
        st = mock.Mock(stdout=" M studiolo.py\n", returncode=0)
        with mock.patch("subprocess.run", return_value=st), mock.patch.object(U, "_spawn_after_exit") as sp:
            with self.assertRaises(RuntimeError):
                U.prepare({"method": "git"}, "/x", False, lambda d, t: None, lambda: False)
        sp.assert_not_called()


if __name__ == "__main__":
    unittest.main()
