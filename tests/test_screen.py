"""Cattura dello schermo: ogni sistema col suo modo, annullare non è un errore, i file temporanei spariscono."""
import subprocess
import time
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fakes
import screen


def wait(events, n):
    for _ in range(200):
        if sum(k == "screen_shot" for k, _ in events) >= n:
            return
        time.sleep(0.02)
    raise AssertionError("nessuna risposta")

PNG = b"\x89PNG\r\n\x1a\nfinto"


def fake_run(write=True, rc=0, stdout=""):
    calls = []

    def run(argv, **kw):
        calls.append(argv)
        if write and rc == 0:
            target = next((a for a in argv if str(a).endswith(".png")), None)
            if target:
                Path(target).write_bytes(PNG)
        return subprocess.CompletedProcess(argv, rc, stdout=stdout, stderr=b"" if "text" not in kw else "")
    return run, calls


class Capture(unittest.TestCase):
    def test_macos(self):
        run, calls = fake_run()
        self.assertEqual(screen.capture(run, "darwin"), PNG)
        self.assertEqual(calls[0][:3], ["screencapture", "-i", "-x"])
        run, _ = fake_run(write=False, rc=1)                  # Esc
        self.assertIsNone(screen.capture(run, "darwin"))

    def test_windows(self):
        run, calls = fake_run()
        self.assertEqual(screen.capture(run, "win32"), PNG)
        self.assertEqual(calls[0][0], "powershell")
        run, _ = fake_run(rc=1)
        with self.assertRaises(screen.ScreenError):
            screen.capture(run, "win32")

    def test_linux_portal(self):
        shot = Path(tempfile.mkdtemp()) / "Schermata.png"
        shot.write_bytes(PNG)
        run, calls = fake_run(write=False, stdout=str(shot) + "\n")
        with mock.patch.dict("os.environ", {"WAYLAND_DISPLAY": "wayland-0"}):
            self.assertEqual(screen.capture(run, "linux"), PNG)
        self.assertIn("org.freedesktop.portal.Screenshot", calls[0][2])
        self.assertFalse(shot.exists())                       # non resta in Immagini
        run, _ = fake_run(write=False, stdout="CANCELLED\n")
        with mock.patch.dict("os.environ", {"WAYLAND_DISPLAY": "wayland-0"}):
            self.assertIsNone(screen.capture(run, "linux"))

    def test_portal_script_compiles(self):
        compile(screen.PORTAL_SCRIPT, "portal", "exec")


class Backend(unittest.TestCase):
    def test_events(self):
        h, events, _ = fakes.make()
        with mock.patch.object(screen, "capture", lambda: PNG):
            h.do_screen_capture({})
            wait(events, 1)
        self.assertIn("data", [p for k, p in events if k == "screen_shot"][-1])
        with mock.patch.object(screen, "capture", lambda: None):
            h.do_screen_capture({})
            wait(events, 2)
        self.assertTrue([p for k, p in events if k == "screen_shot"][-1].get("cancelled"))
        def boom():
            raise screen.ScreenError("niente")
        with mock.patch.object(screen, "capture", boom):
            h.do_screen_capture({})
            wait(events, 3)
        self.assertEqual([p for k, p in events if k == "screen_shot"][-1]["error"], "niente")


if __name__ == "__main__":
    unittest.main()
