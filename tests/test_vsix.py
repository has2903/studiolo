"""＋ Aggiungi a VS Code: l'estensione costruita sa come avviare questa copia di Studiolo."""
import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_vsix", ROOT / "vscode" / "build_vsix.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


class VsixTest(unittest.TestCase):
    def read(self, vsix):
        with zipfile.ZipFile(vsix) as z:
            return json.loads(z.read("extension/build.json")), z.namelist()

    def test_source_install(self):
        info, names = self.read(b.build(folder="/src/studiolo", out_dir=tempfile.mkdtemp()))
        self.assertEqual(info, {"folder": "/src/studiolo"})
        self.assertIn("extension/extension.js", names)
        self.assertIn("extension.vsixmanifest", names)

    def test_packaged_app_install(self):
        info, _ = self.read(b.build(folder="C:/S/_internal", cmd=["C:/S/Studiolo.exe", "--vscode"], data="C:/U/Studiolo/data",
                                    out_dir=tempfile.mkdtemp()))
        self.assertEqual(info["cmd"], ["C:/S/Studiolo.exe", "--vscode"])
        self.assertEqual(info["data"], "C:/U/Studiolo/data")

    def test_editors_shape(self):
        for name, cmd in b.editors():
            self.assertIn(name, ("VS Code", "VSCodium"))
            self.assertTrue(cmd and all(isinstance(c, str) for c in cmd))


if __name__ == "__main__":
    unittest.main()
