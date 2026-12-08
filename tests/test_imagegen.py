"""Installazione della generazione di immagini su ogni sistema (senza scaricare davvero nulla)."""
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import fakes  # noqa: F401
import imagegen

NAMES = ["cudart-sd-bin-win-cu12-x64.zip", "sd-master-x-bin-Darwin-macOS-26-arm64.zip",
         "sd-master-x-bin-Linux-Ubuntu-26.04-x86_64-rocm.zip", "sd-master-x-bin-Linux-Ubuntu-26.04-x86_64-vulkan.zip",
         "sd-master-x-bin-Linux-Ubuntu-26.04-x86_64.zip", "sd-master-x-bin-win-cpu-x64.zip",
         "sd-master-x-bin-win-cuda12-x64.zip", "sd-master-x-bin-win-vulkan-x64.zip"]


class PickAssets(unittest.TestCase):
    def test_each_system(self):
        p = imagegen.pick_assets
        self.assertEqual(p(NAMES, "Linux", "x86_64", True), ["sd-master-x-bin-Linux-Ubuntu-26.04-x86_64-vulkan.zip"])
        self.assertEqual(p(NAMES, "Windows", "AMD64", True),
                         ["sd-master-x-bin-win-cuda12-x64.zip", "cudart-sd-bin-win-cu12-x64.zip"])
        self.assertEqual(p(NAMES, "Windows", "AMD64", False), ["sd-master-x-bin-win-vulkan-x64.zip"])
        self.assertEqual(p(NAMES, "Darwin", "arm64", False), ["sd-master-x-bin-Darwin-macOS-26-arm64.zip"])
        self.assertEqual(p(NAMES, "Darwin", "x86_64", False), [None])     # Mac Intel: nessuna versione pronta


def zip_bytes(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return b.getvalue()


class Install(unittest.TestCase):
    def test_downloads_models_and_program_from_a_subfolder(self):
        cli = imagegen.SD_CLI.name
        archives = {"sd-master-x-bin-Linux-Ubuntu-26.04-x86_64-vulkan.zip":
                    zip_bytes({f"build/bin/{cli}": b"exe", "build/bin/libstable-diffusion.so": b"lib", "README.md": b"r"})}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fetched = []

            def fake_download(url, dest, log, should_stop, label):
                fetched.append(dest.name)
                dest.write_bytes(archives.get(dest.name, b"weights"))
                log(label, 1, 1)
            release = io.BytesIO(json.dumps({"assets": [{"name": n, "browser_download_url": "https://x/" + n} for n in NAMES]}).encode())
            with mock.patch.multiple(imagegen, ROOT=root, BIN=root / "bin", MODELS=root / "models", SD_CLI=root / "bin" / cli,
                                     _download=fake_download), \
                    mock.patch.object(imagegen.urllib.request, "urlopen", return_value=release), \
                    mock.patch.object(imagegen.platform, "system", return_value="Linux"):
                imagegen.install(lambda *a: None)
                self.assertEqual(sorted(p.name for p in (root / "models").iterdir()), sorted(n for n, _, _ in imagegen.MODEL_FILES))
                self.assertEqual((root / "bin" / cli).read_bytes(), b"exe")
                self.assertTrue((root / "bin" / "libstable-diffusion.so").exists())
                self.assertFalse((root / "bin" / "README.md").exists())
                n = len(fetched)
                imagegen.install(lambda *a: None)          # già tutto presente: niente da scaricare
                self.assertEqual(len(fetched), n)


if __name__ == "__main__":
    unittest.main()
