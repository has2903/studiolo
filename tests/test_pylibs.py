"""Librerie per run_python: nel Python di sistema non si installa nulla, si crea l'ambiente dell'app."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fakes  # noqa: F401
import pylibs


class Probe(unittest.TestCase):
    def test_reports_missing_and_env(self):
        with mock.patch.dict(pylibs.LIBS, {"json": "json", "modulo_che_non_esiste": "x"}, clear=True):
            info = pylibs.probe(sys.executable)
        self.assertEqual(info["missing"], ["modulo_che_non_esiste"])
        self.assertIn("env", info)

    def test_broken_interpreter(self):
        self.assertIn("error", pylibs.probe("/percorso/che/non/esiste/python"))


@unittest.skipUnless(os.environ.get("STUDIOLO_NET_TESTS"), "scarica da PyPI: STUDIOLO_NET_TESTS=1")
class InstallForReal(unittest.TestCase):
    def test_system_python_gets_an_app_env(self):
        system = "/usr/bin/python3"
        if pylibs.probe(system).get("env", True):
            self.skipTest("serve un Python di sistema")
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(pylibs.LIBS, {"pyfiglet": "pyfiglet"}, clear=True):
            env = Path(d) / "pyenv"
            with mock.patch.object(pylibs, "ENV", env):
                lines = []
                py = pylibs.install(system, lines.append)
                self.assertEqual(py, str(env / "bin/python"))
                self.assertEqual(pylibs.probe(py)["missing"], [])
                self.assertEqual(pylibs.install(py, lines.append), py)      # già tutto presente
                self.assertTrue(any("pyfiglet" in x for x in lines))


if __name__ == "__main__":
    unittest.main()
