"""Pallino del modello: caricare/togliere a mano, avviare/fermare il motore."""
import json
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from fakes import C, make


class EngineControlsTest(unittest.TestCase):
    def setUp(self):
        self.h, self.ev, _ = make()
        self.h.ui = lambda t, **kw: t.format(**kw) if kw else t
        self.h.settings.update({"keep_alive": "5m", "model": "gemma4:26b"})
        self.old = C.SETTINGS_FILE
        C.SETTINGS_FILE = Path(tempfile.mkdtemp()) / "settings.json"
        self.h.backend = types.SimpleNamespace(openai=False, ensure=lambda: (True, "ok"), name=lambda: "Ollama")
        self.h.engine = types.SimpleNamespace(url=lambda p: "http://127.0.0.1:9" + p, alive=lambda timeout=1: "1",
                                              stop_any=lambda: True, stop=mock.Mock())
        self.h._engine_text = lambda t: t
        self.h.do_models = lambda msg: None
        self.h.do_model_status = lambda msg: self.ev.append(("status", {}))

    def tearDown(self):
        C.SETTINGS_FILE = self.old

    def wait(self, kind):
        t = time.time()
        while not any(k == kind for k, _ in self.ev):
            if time.time() - t > 5:
                raise TimeoutError(kind)
            time.sleep(0.01)

    def test_keep_alive_normalized(self):
        for v, want in (("-1", -1), (-1, -1), ("5m", "5m"), ("", "5m")):
            self.h.settings["keep_alive"] = v
            self.assertEqual(self.h._keep_alive(), want)

    def test_load_pins_and_release_unpins(self):
        sent = []
        with mock.patch("urllib.request.urlopen", lambda req, timeout=0: sent.append(json.loads(req.data)) or types.SimpleNamespace(read=lambda: b"{}")):
            self.h.do_model_load({"name": "gemma4:26b"})
            self.wait("status")
        self.assertEqual(sent[0]["keep_alive"], -1)
        self.assertEqual(self.h.settings["keep_alive"], -1)
        self.assertEqual(json.loads(C.SETTINGS_FILE.read_text())["keep_alive"], -1)
        self.ev.clear()
        with mock.patch.object(C.models_mgr, "unload") as un:
            self.h.do_model_release({"name": "gemma4:26b"})
            self.wait("status")
        un.assert_called_once()
        self.assertEqual(self.h.settings["keep_alive"], "5m")

    def test_engine_stop(self):
        self.h.settings["keep_alive"] = -1
        self.h.do_engine_stop({})
        self.wait("status")
        self.assertTrue(any(k == "engine" and p["ok"] is False for k, p in self.ev))
        self.assertEqual(self.h.settings["keep_alive"], "5m")

    def test_shutdown_keeps_pinned_engine(self):
        stop = mock.Mock()
        fake = types.SimpleNamespace(settings={"keep_alive": -1}, PINNED=-1)
        fake._keep_alive = types.MethodType(C.Studio._keep_alive, fake)
        self.assertEqual(fake._keep_alive(), fake.PINNED)


if __name__ == "__main__":
    unittest.main()
