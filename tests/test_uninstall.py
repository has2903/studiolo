"""Disinstallare: cosa c'è, cosa si toglie, il programma solo dopo la chiusura. Tutto in cartelle temporanee."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fakes  # noqa: F401
import uninstall as U


def touch(p, n=10):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * n)


class UninstallTest(unittest.TestCase):
    def setUp(self):
        t = Path(tempfile.mkdtemp())
        self.prog, self.home = t / "Studiolo", t / "AppHome"
        touch(self.prog / "studiolo.py", 100)
        touch(self.prog / "data" / "chats" / "c.json", 5)
        touch(self.prog / "imagegen" / "models" / "m.bin", 50)
        touch(self.home / "models" / "blobs" / "b", 1000)
        touch(self.home / "ollama" / "bin" / "ollama", 200)
        touch(self.home / "pyenv" / "lib" / "x.py", 30)
        self.settings = {"models_dir": str(self.home / "models")}
        self.voice = mock.patch.object(U, "_voice_env", lambda: None)
        self.voice.start()

    def tearDown(self):
        self.voice.stop()

    def inv(self):
        return {i["key"]: i for i in U.inventory(self.prog, self.prog / "data", self.settings, False, app_home=self.home)}

    def test_inventory(self):
        i = self.inv()
        self.assertEqual(i["models"]["size"], 1000)
        self.assertFalse(i["models"]["default"])
        self.assertFalse(i["engine"]["default"])
        self.assertTrue(i["extras"]["fixed"])
        self.assertTrue(i["data"]["inside_program"] and i["images"]["inside_program"])
        self.assertEqual(i["program"]["size"], 100)          # senza contare dati e immagini due volte
        self.assertTrue(i["program"]["fixed"])

    def test_git_copy_is_optional(self):
        (self.prog / ".git").mkdir()
        p = self.inv()["program"]
        self.assertFalse(p["fixed"] or p["default"])
        self.assertIn("git", p["note"])

    def test_remove_keeps_unchosen(self):
        items = list(self.inv().values())
        U.remove_now(items, {"extras", "engine", "program"}, keep={"program"})
        self.assertFalse((self.home / "ollama").exists())
        self.assertFalse((self.home / "pyenv").exists())
        self.assertTrue((self.home / "models" / "blobs" / "b").exists())
        self.assertTrue((self.prog / "studiolo.py").exists())     # il programma solo dopo la chiusura

    def test_after_exit_script(self):
        with mock.patch("subprocess.Popen") as po:
            sc = U.remove_after_exit([self.prog], pid=12345, also_empty=[self.home])
        txt = sc.read_text()
        self.assertIn("12345", txt)
        self.assertIn(str(self.prog), txt)
        po.assert_called_once()
        sc.unlink()


if __name__ == "__main__":
    unittest.main()
