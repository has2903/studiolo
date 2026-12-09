"""Il motore che finisce la memoria della scheda video (chat lunghe con immagini): un nuovo tentativo senza le
immagini vecchie, e un messaggio chiaro invece di una risposta vuota o di un errore lungo."""
import unittest
from unittest import mock

import fakes
import studiolo

OOM = RuntimeError('an error was encountered while running the model: cudaMalloc failed: out of memory\nGGML_ASSERT(...)')


class Resp:
    """Risposta finta del motore: righe come quelle di Ollama."""
    def __init__(self, lines):
        self.lines = lines

    def __enter__(self):
        return iter(self.lines)

    def __exit__(self, *a):
        return False


class Backend:
    def __init__(self, *answers):
        self.answers, self.bodies = list(answers), []

    def chat(self, body, timeout=0):
        self.bodies.append({"images": [len(m.get("images") or []) for m in body["messages"]]})
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return Resp(a)


def app(*answers):
    h, events, _ = fakes.make()
    h._stream_once = studiolo.Studio._stream_once.__get__(h)
    h._stream_once_raw = studiolo.Studio._stream_once_raw.__get__(h)
    h.backend = Backend(*answers)
    return h, events


def body():
    return {"messages": [{"role": "user", "content": "a", "images": ["i1"]}, {"role": "assistant", "content": "ok"},
                         {"role": "user", "content": "b", "images": ["i2"]}, {"role": "assistant", "content": "ok"},
                         {"role": "user", "content": "c", "images": ["i3"]}]}


OK = [{"message": {"content": "fatto"}, "done": False}, {"message": {}, "done": True, "eval_count": 1}]


class EngineOOM(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(studiolo.time, "sleep", lambda s: None)
        p.start()
        self.addCleanup(p.stop)

    def test_retry_without_old_images(self):
        h, events = app(OOM, OK)
        text, _, _ = h._stream_once("r", body(), {"stop": False})
        self.assertEqual(text, "fatto")
        self.assertEqual(h.backend.bodies[1]["images"], [0, 0, 0, 0, 1])     # resta solo l'immagine della domanda
        self.assertTrue(any(k == "toast" for k, _ in events))

    def test_cut_stream_is_not_an_empty_answer(self):
        h, _ = app([{"message": {"content": ""}, "done": False}], OK)        # risposta chiusa senza «done»
        text, _, _ = h._stream_once("r", body(), {"stop": False})
        self.assertEqual(text, "fatto")

    def test_second_failure_gives_a_clear_message(self):
        h, _ = app(OOM, OOM)
        with self.assertRaises(RuntimeError) as e:
            h._stream_once("r", body(), {"stop": False})
        self.assertIn("memoria", str(e.exception))
        self.assertNotIn("GGML", str(e.exception))

    def test_other_errors_unchanged(self):
        h, _ = app(RuntimeError("model not found"))
        with self.assertRaises(RuntimeError) as e:
            h._stream_once("r", body(), {"stop": False})
        self.assertEqual(str(e.exception), "model not found")
        self.assertEqual(len(h.backend.bodies), 1)


if __name__ == "__main__":
    unittest.main()
