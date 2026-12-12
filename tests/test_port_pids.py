"""Fermare il motore su ogni sistema: chi è in ascolto sulla porta."""
import types
import unittest
from unittest import mock

import fakes  # noqa: F401  (mette la cartella del programma nel percorso)
import osutil

NETSTAT = """
Connessioni attive
  Proto  Indirizzo locale       Indirizzo esterno      Stato           PID
  TCP    127.0.0.1:11435        0.0.0.0:0              LISTENING       4242
  TCP    127.0.0.1:11435        127.0.0.1:50000        ESTABLISHED     4242
  TCP    0.0.0.0:114350         0.0.0.0:0              LISTENING       7
  TCP    [::]:445               [::]:0                 LISTENING       4
"""


class PortPidsTest(unittest.TestCase):
    def test_windows_netstat(self):
        with mock.patch.object(osutil, "WINDOWS", True), \
             mock.patch("subprocess.run", lambda *a, **k: types.SimpleNamespace(stdout=NETSTAT)):
            self.assertEqual(osutil.pids_on_port(11435), [4242])

    def test_lsof(self):
        with mock.patch.object(osutil, "WINDOWS", False), \
             mock.patch("subprocess.run", lambda *a, **k: types.SimpleNamespace(stdout="123\n456\n")):
            self.assertEqual(osutil.pids_on_port(11435), [123, 456])

    def test_missing_tool(self):
        def boom(*a, **k):
            raise FileNotFoundError("lsof")
        with mock.patch.object(osutil, "WINDOWS", False), mock.patch("subprocess.run", boom):
            self.assertEqual(osutil.pids_on_port(11435), [])


if __name__ == "__main__":
    unittest.main()
