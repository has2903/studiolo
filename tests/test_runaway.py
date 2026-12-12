"""Un passaggio che finisce per il tetto di token (done_reason "length") senza testo né strumenti: errore chiaro,
non una risposta vuota dopo dieci minuti."""
import contextlib
import types
import unittest

from fakes import make


def backend(chunks):
    @contextlib.contextmanager
    def chat(body, timeout=600):
        yield iter(chunks)
    return types.SimpleNamespace(chat=chat)


class RunawayTest(unittest.TestCase):
    def setUp(self):
        self.h, self.ev, _ = make()
        self.h.ui = lambda t, **kw: t.format(**kw) if kw else t

    def test_silent_runaway_is_an_error(self):
        self.h.backend = backend([{"message": {"content": ""}, "done": True, "done_reason": "length", "eval_count": 12288}])
        with self.assertRaises(RuntimeError) as e:
            self.h._stream_once_raw("r", {}, {"stop": False})
        self.assertIn("12288 token", str(e.exception))

    def test_long_answer_is_kept_with_a_note(self):
        self.h.backend = backend([{"message": {"content": "testo"}}, {"message": {}, "done": True, "done_reason": "length", "eval_count": 9}])
        text, calls, _ = self.h._stream_once_raw("r", {}, {"stop": False})
        self.assertEqual(text, "testo")
        self.assertTrue(any(k == "toast" and "troppo lunga" in p["text"] for k, p in self.ev))

    def test_normal_answer(self):
        self.h.backend = backend([{"message": {"content": "ok"}, "done": True, "done_reason": "stop"}])
        self.assertEqual(self.h._stream_once_raw("r", {}, {"stop": False})[0], "ok")


if __name__ == "__main__":
    unittest.main()
