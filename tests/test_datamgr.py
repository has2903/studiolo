"""🗂 Dati: parti della cartella, allegati usati o no, cosa si può togliere."""
import json
import tempfile
import time
import unittest
from pathlib import Path

from fakes import C, make
import datamgr


class DataMgrTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        (self.data / "chats").mkdir()
        (self.data / "files" / "2026-12-12 a.pdf").mkdir(parents=True)
        (self.data / "files" / "2026-12-12 a.pdf" / "a.pdf").write_bytes(b"x" * 100)
        (self.data / "files" / "2026-12-12 b.pdf").mkdir()
        (self.data / "files" / "2026-12-12 b.pdf" / "b.pdf").write_bytes(b"y" * 50)
        (self.data / "settings.json").write_text("{}")
        (self.data / "ollama.log").write_text("log")
        a = str(self.data / "files" / "2026-12-12 a.pdf" / "a.pdf")
        for cid in ("c1", "c2"):
            (self.data / "chats" / f"{cid}.json").write_text(json.dumps(
                {"id": cid, "title": cid.upper(), "messages": [{"role": "user", "content": f"(file originale: `{a}`)" if cid == "c1" else "ciao"}]}))

    def test_info_parts_and_usage(self):
        d = datamgr.info(self.data)
        files = next(p for p in d["parts"] if p["key"] == "files")
        self.assertEqual((files["count"], files["unused"], files["unused_size"]), (2, 1, 50))
        used = {i["name"]: [c["id"] for c in i["chats"]] for i in d["items"]}
        self.assertEqual(used, {"2026-12-12 a.pdf": ["c1"], "2026-12-12 b.pdf": []})
        self.assertEqual(next(p for p in d["parts"] if p["key"] == "settings.json")["how"], "keep")

    def test_only_used_by(self):
        self.assertEqual([i["name"] for i in datamgr.only_used_by(self.data, "c1")], ["2026-12-12 a.pdf"])
        self.assertEqual(datamgr.only_used_by(self.data, "c2"), [])

    def test_removable_never_outside(self):
        self.assertTrue(datamgr.removable(self.data, self.data / "files" / "2026-12-12 b.pdf"))
        self.assertTrue(datamgr.removable(self.data, self.data / "ollama.log"))
        for bad in (self.data / "settings.json", self.data / "chats" / "c1.json", self.data / "files",
                    self.data / "files" / ".." / ".." , "/etc/passwd", self.data / "files" / "2026-12-12 b.pdf" / "b.pdf"):
            self.assertIsNone(datamgr.removable(self.data, bad), bad)


class DeleteChatOffersFilesTest(unittest.TestCase):
    def test_delete_chat_reports_its_own_files(self):
        old = (C.DATA, C.CHATS)
        data = Path(tempfile.mkdtemp())
        C.DATA, C.CHATS = data, data / "chats"
        try:
            (data / "files" / "x").mkdir(parents=True)
            (data / "files" / "x" / "r.pdf").write_bytes(b"z")
            h, ev, _ = make()
            h.send_chats = lambda: None
            trashed = []
            h.trash = lambda p: (trashed.append(Path(p)), Path(p).unlink())
            h.do_save_chat({"chat": {"id": "k1", "title": "T", "messages": [{"role": "user", "content": str(data / "files" / "x" / "r.pdf")}]}})
            h.do_delete_chat({"id": "k1"})
            left = [p for k, p in ev if k == "chat_files_left"]
            self.assertEqual(len(left), 1)
            self.assertEqual(left[0]["items"][0]["path"], str(data / "files" / "x"))
            ev.clear()
            h.trash = lambda p: trashed.append(Path(p))
            h.do_data_trash({"paths": [left[0]["items"][0]["path"], str(data / "chats")], "refresh": False})
            self.assertEqual(trashed[-1], (data / "files" / "x").resolve())   # macOS /private/var, Windows RUNNER~1
            self.assertNotIn((data / "chats").resolve(), trashed)
        finally:
            C.DATA, C.CHATS = old


if __name__ == "__main__":
    unittest.main()
