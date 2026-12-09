"""Traduzione di documenti: il testo cambia, il formato resta; gruppi che non tornano si traducono un pezzo alla volta."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fakes
import studiolo
import translate
from test_office import PY, MAKE


def fake_ask(prompt, schema):
    """Traduttore finto: mette «EN:» davanti a ogni pezzo."""
    parts = [p.split("] ", 1)[1] for p in prompt.split("\n\n") if p.startswith("[") and "] " in p]
    return json.dumps({"t": ["EN:" + p for p in parts]})


class Segments(unittest.TestCase):
    def test_bad_batch_falls_back_to_one_by_one(self):
        calls = []

        def ask(prompt, schema):
            calls.append(prompt)
            if len(calls) == 1:
                return json.dumps({"t": ["solo uno"]})          # 3 pezzi, 1 risposta: non torna
            return fake_ask(prompt, schema)
        out = translate.translate_segments([[0, "uno"], [1, "due"], [2, "tre"]], "inglese", ask)
        self.assertEqual([t for _, t in out], ["EN:uno", "EN:due", "EN:tre"])
        self.assertEqual(len(calls), 4)

    def test_markdown_code_untouched(self):
        d = Path(tempfile.mkdtemp())
        src = d / "a.md"
        src.write_text("# Titolo\n\nCiao mondo.\n\n```python\nprint('ciao')\n```\n\nFine.", encoding="utf-8")
        segs, ext = translate.extract(src, "python3")
        done = translate.translate_segments(segs, "inglese", fake_ask)
        out = d / "b.md"
        translate.write(src, ext, done, out, "python3")
        text = out.read_text(encoding="utf-8")
        self.assertIn("EN:# Titolo", text)
        self.assertIn("```python\nprint('ciao')\n```", text)
        self.assertIn("EN:Fine.", text)


@unittest.skipUnless(PY, "serve un Python con python-docx, openpyxl e python-pptx")
class Office(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        p = mock.patch.object(studiolo, "DATA", self.data)
        p.start()
        self.addCleanup(p.stop)
        self.h, self.events, _ = fakes.make()
        self.h.settings["python"] = PY
        rc, items = self.h.exec_code("python", MAKE, lambda s, t: None, key="k", sandbox=True, timeout=60)
        self.files = {i["name"]: i["file"] for i in items if "file" in i}

    def roundtrip(self, name):
        segs, ext = translate.extract(self.files[name], PY)
        out = self.data / ("tr-" + name)
        translate.write(self.files[name], ext, translate.translate_segments(segs, "inglese", fake_ask), out, PY)
        return segs, out

    def test_word_powerpoint_excel(self):
        import subprocess
        segs, out = self.roundtrip("relazione.docx")
        self.assertIn("Relazione", [t for _, t in segs])
        r = subprocess.run([PY, "-c", "import docx,sys; d=docx.Document(sys.argv[1]); print(d.paragraphs[0].style.name, d.paragraphs[0].text, d.tables[0].cell(0,0).text)", out], capture_output=True, text=True)
        self.assertEqual(r.stdout.split(), ["Heading", "1", "EN:Relazione", "EN:a"])
        segs, out = self.roundtrip("slide.pptx")
        r = subprocess.run([PY, "-c", "import pptx,sys; s=pptx.Presentation(sys.argv[1]).slides[0]; print(s.shapes.title.text)", out], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "EN:Titolo")
        self.files["tro.pdf"] = str(Path(__file__).parent / "fixtures/papers/tro2019.pdf")
        segs, out = self.roundtrip("tro.pdf")
        r = subprocess.run([PY, "-c", "import docx,sys; print(docx.Document(sys.argv[1]).paragraphs[0].text)", out], capture_output=True, text=True)
        self.assertTrue(r.stdout.startswith("EN:"), r.stdout + r.stderr)
        segs, out = self.roundtrip("conti.xlsx")
        self.assertEqual(segs, [])                       # numeri e formule non si traducono

    def test_tool_call(self):
        with mock.patch.object(translate, "translate_segments", lambda segs, lang, ask, **k: [[w, "EN:" + t] for w, t in segs]):
            res = self.h._translate_call("r", {"path": self.files["slide.pptx"], "target_language": "inglese"}, {"stop": False}, {})
        self.assertIn("slide (en).pptx", res["content"])
        end = [p for k, p in self.events if k == "tool_end"][-1]
        self.assertEqual(end["code"], 0)
        self.assertTrue(Path(end["images"][0]["file"]).is_file())
        res = self.h._translate_call("r", {"path": "/etc/passwd", "target_language": "inglese"}, {"stop": False}, {})
        self.assertIn("Errore", res["content"])


if __name__ == "__main__":
    unittest.main()
