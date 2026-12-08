import json
import tempfile
import unittest
from pathlib import Path

from fakes import C, make


class SaveGuardTest(unittest.TestCase):
    def setUp(self):
        self.old = C.CHATS
        C.CHATS = Path(tempfile.mkdtemp())
        self.h, _, _ = make()
        self.h.send_chats = lambda: None

    def tearDown(self):
        C.CHATS = self.old

    def test_never_replaces_a_chat_with_an_empty_one(self):
        self.h.do_save_chat({"chat": {"id": "c1", "title": "t", "messages": [{"role": "user", "content": "ciao"}]}})
        self.h.do_save_chat({"chat": {"id": "c1", "title": "t", "compact": {"upto": 3}}})      # senza messaggi
        saved = json.loads((C.CHATS / "c1.json").read_text())
        self.assertEqual(len(saved["messages"]), 1)

    def test_set_compact_keeps_messages(self):
        self.h.do_save_chat({"chat": {"id": "c2", "title": "t", "messages": [{"role": "user", "content": "a"}] * 4}})
        self.h.do_chat_set_compact({"id": "c2", "compact": {"upto": 2, "summary": "s"}})
        saved = json.loads((C.CHATS / "c2.json").read_text())
        self.assertEqual(len(saved["messages"]), 4)
        self.assertEqual(saved["compact"]["summary"], "s")


if __name__ == "__main__":
    unittest.main()
