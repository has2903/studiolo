"""Download di un modello interrotto chiudendo l'app: resta in sospeso e riparte al prossimo avvio."""
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from fakes import C, make


class PullResumeTest(unittest.TestCase):
    def setUp(self):
        self.h, self.ev, _ = make()
        self.h.ui = lambda t, **kw: t.format(**kw) if kw else t
        self.old = C.SETTINGS_FILE
        C.SETTINGS_FILE = Path(tempfile.mkdtemp()) / "settings.json"
        self.h.pulls = {}
        self.h.backend = types.SimpleNamespace(openai=False)
        self.h.engine = types.SimpleNamespace(url=lambda p: "http://127.0.0.1:9" + p)
        self.h.do_models = self.h.do_models_info = lambda msg: None

    def tearDown(self):
        C.SETTINGS_FILE = self.old

    def wait(self, cond):
        t = time.time()
        while not cond():
            if time.time() - t > 5:
                raise TimeoutError
            time.sleep(0.01)

    def test_close_keeps_pending_then_resume(self):
        gate = threading.Event()

        def fake_pull(url, name, prog, stop):
            gate.wait(5)
            raise ConnectionError("motore fermato")     # la chiusura dell'app ferma il motore a metà
        with mock.patch.object(C.models_mgr, "pull", fake_pull):
            self.h.do_model_pull({"name": "qwen3.8:27b"})
            self.assertEqual(self.h.settings["pending_pulls"], ["qwen3.8:27b"])
            self.h._closing = True
            gate.set()
            time.sleep(0.2)
        self.assertEqual(self.h.settings["pending_pulls"], ["qwen3.8:27b"])
        # nuovo avvio: riprende e, finito, lo toglie dall'elenco
        self.h._closing = False
        self.h.pulls = {}
        with mock.patch.object(C.models_mgr, "pull", lambda url, name, prog, stop: True):
            self.h._resume_pulls()
            self.wait(lambda: not self.h.settings["pending_pulls"])
        self.assertTrue(any(k == "model_pull" and p.get("ok") for k, p in self.ev))
        self.assertTrue(any(k == "toast" and "Riprendo" in p["text"] for k, p in self.ev))

    def test_user_cancel_forgets(self):
        with mock.patch.object(C.models_mgr, "pull", lambda url, name, prog, stop: False):
            self.h.do_model_pull({"name": "x:1b"})
            self.wait(lambda: "x:1b" not in self.h.pulls)
        self.assertEqual(self.h.settings["pending_pulls"], [])

    def test_page_save_does_not_restore_old_list(self):
        self.h.settings["pending_pulls"] = []
        self.h.do_save_settings({"settings": {"pending_pulls": ["vecchio"], "num_ctx": 4096}, "quiet": True})
        self.assertEqual(self.h.settings["pending_pulls"], [])


if __name__ == "__main__":
    unittest.main()
