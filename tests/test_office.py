"""Documenti creati dal codice (Word, Excel, PowerPoint): si tengono e si aprono o salvano; allegati Word e
PowerPoint: testo per gemma e file modificabile."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fakes
import datafile
import pylibs
import studiolo


def office_python():
    for py in (studiolo.default_python(), "/home/has/micromamba/envs/vision/bin/python"):
        if Path(py).exists() and not {"docx", "pptx", "openpyxl"} & set(pylibs.probe(py).get("missing", ["docx"])):
            return py
    return None


PY = office_python()
MAKE = """
import docx, openpyxl, pptx
d = docx.Document(); d.add_heading("Relazione", 1); d.add_paragraph("Testo."); t = d.add_table(rows=2, cols=2)
t.cell(0, 0).text = "a"; t.cell(1, 1).text = "b"; d.save("relazione.docx")
wb = openpyxl.Workbook(); ws = wb.active; ws["A1"] = 2; ws["A2"] = 3; ws["A3"] = "=SUM(A1:A2)"; wb.save("conti.xlsx")
p = pptx.Presentation(); s = p.slides.add_slide(p.slide_layouts[1]); s.shapes.title.text = "Titolo"
s.placeholders[1].text = "punto uno"; p.save("slide.pptx")
print("ok")
"""


@unittest.skipUnless(PY, "serve un Python con python-docx, openpyxl e python-pptx")
class Outputs(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        p = mock.patch.object(studiolo, "DATA", self.data)
        p.start()
        self.addCleanup(p.stop)
        self.h, self.events, _ = fakes.make()
        self.h.settings["python"] = PY

    def test_files_made_by_code_are_kept(self):
        out = []
        rc, items = self.h.exec_code("python", MAKE, lambda s, t: out.append(t), key="k", sandbox=True, timeout=60)
        self.assertEqual(rc, 0, "".join(out))
        files = {i["name"]: i for i in items if "file" in i}
        self.assertEqual(set(files), {"relazione.docx", "conti.xlsx", "slide.pptx"})
        for f in files.values():
            self.assertTrue(Path(f["file"]).is_file())
            self.assertTrue(Path(f["file"]).resolve().is_relative_to((self.data / "outputs").resolve()))
        self.assertNotIn("main.py", files)
        rc, items = self.h.exec_code("python", "import os; os.makedirs('.cache/x', exist_ok=True); open('.cache/x/a.json','w').write('{}')",
                                     lambda s, t: None, key="k3", sandbox=True, timeout=60)
        self.assertFalse([i for i in items if "file" in i], "le cache nascoste non sono file per l'utente")
        # aprire o salvare: solo file di data/outputs
        opened = []
        self.h.open_uri = opened.append
        self.h.do_open_output({"path": files["conti.xlsx"]["file"]})
        self.assertTrue(opened and opened[0].endswith("conti.xlsx"))
        self.h.do_open_output({"path": "/etc/passwd"})
        self.assertEqual(len(opened), 1)
        self.assertIn("Impossibile aprire", [p for k, p in self.events if k == "toast"][-1]["text"])

    def test_attached_word_and_powerpoint(self):
        work = Path(tempfile.mkdtemp())
        rc, items = self.h.exec_code("python", MAKE, lambda s, t: None, key="k2", sandbox=True, timeout=60)
        files = {i["name"]: i["file"] for i in items if "file" in i}
        info = datafile.doc_text(files["relazione.docx"], PY)
        self.assertIn("# Relazione", info["text"])
        self.assertIn("a |", info["text"])
        info = datafile.doc_text(files["slide.pptx"], PY)
        self.assertIn("[Diapositiva 1]", info["text"])
        self.assertIn("punto uno", info["text"])
        self.assertIn("file `", datafile.describe_doc("slide.pptx", files["slide.pptx"], info["text"]))
        del work


if __name__ == "__main__":
    unittest.main()
