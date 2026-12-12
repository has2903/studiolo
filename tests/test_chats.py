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
        saved = json.loads(C.chat_file("c1").read_text())
        self.assertEqual(len(saved["messages"]), 1)

    def test_set_compact_keeps_messages(self):
        self.h.do_save_chat({"chat": {"id": "c2", "title": "t", "messages": [{"role": "user", "content": "a"}] * 4}})
        self.h.do_chat_set_compact({"id": "c2", "compact": {"upto": 2, "summary": "s"}})
        saved = json.loads(C.chat_file("c2").read_text())
        self.assertEqual(len(saved["messages"]), 4)
        self.assertEqual(saved["compact"]["summary"], "s")


class ReadableNamesTest(unittest.TestCase):
    def setUp(self):
        self.old = C.CHATS
        C.CHATS = Path(tempfile.mkdtemp())
        self.h, _, _ = make()
        self.h.send_chats = lambda: None

    def tearDown(self):
        C.CHATS = self.old

    def test_name_has_date_title_and_id(self):
        self.h.do_save_chat({"chat": {"id": "abc1", "title": "Bug: parser/lexer?", "messages": [{"role": "user", "content": "x", "time": 1765550000000}]}})
        names = [f.name for f in C.CHATS.glob("*.json")]
        self.assertEqual(len(names), 1)
        self.assertRegex(names[0], r"^\d{4}-\d\d-\d\d Bug parser lexer \[abc1\]\.json$")

    def test_rename_keeps_date_and_one_file(self):
        msg = {"role": "user", "content": "x", "time": 1765550000000}
        self.h.do_save_chat({"chat": {"id": "abc2", "title": "Primo", "messages": [msg]}})
        day = next(C.CHATS.glob("*.json")).name[:10]
        self.h.do_save_chat({"chat": {"id": "abc2", "title": "Secondo", "messages": [msg]}})
        names = [f.name for f in C.CHATS.glob("*.json")]
        self.assertEqual(names, [f"{day} Secondo [abc2].json"])
        self.h.do_load_chat({"id": "abc2"})

    def test_old_names_are_migrated_and_still_found(self):
        (C.CHATS / "old9.json").write_text(json.dumps({"id": "old9", "title": "Vecchia", "messages": [{"role": "user", "content": "a"}]}))
        self.assertTrue(C.chat_file("old9").exists())
        C.migrate_chat_files()
        self.assertFalse((C.CHATS / "old9.json").exists())
        self.assertTrue(C.chat_file("old9").name.endswith("Vecchia [old9].json"))
        self.assertEqual(len(self.h.list_chats()), 1)


if __name__ == "__main__":
    unittest.main()
