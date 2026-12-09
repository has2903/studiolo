"""Lettura dei PDF con poppler (Linux) e con pypdfium2 (Windows, macOS): stessi risultati e stessi errori."""
import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import fakes  # noqa: F401  (mette la cartella dell'app nel percorso)
import pdfutil

FIX = Path(__file__).with_name("fixtures")
WAYS = [w for w, ok in (("poppler", pdfutil._poppler("pdftotext") and pdfutil._poppler("pdftoppm") and pdfutil._poppler("pdfinfo")),
                        ("pdfium", importlib.util.find_spec("pypdfium2"))) if ok]


class PdfUtil(unittest.TestCase):
    def each(self):
        for way in WAYS:
            with self.subTest(way=way):
                os.environ["STUDIOLO_PDF"] = "pdfium" if way == "pdfium" else ""
                yield way
        os.environ.pop("STUDIOLO_PDF", None)

    def test_have_a_way(self):
        self.assertTrue(WAYS, "serve poppler-utils oppure pypdfium2")

    def test_info_and_text(self):
        for _ in self.each():
            self.assertEqual(pdfutil.info(FIX / "two_pages.pdf")[0], 2)
            t = pdfutil.text(FIX / "two_pages.pdf")
            pages = [p for p in t.split("\f") if p.strip()]
            self.assertEqual(len(pages), 2)
            self.assertIn("spiking networks", pages[0])
            self.assertIn("42 mJ", pages[1])
            self.assertIn("42 mJ", pdfutil.text(FIX / "two_pages.pdf", 2, 2))
            self.assertNotIn("spiking", pdfutil.text(FIX / "two_pages.pdf", 2, 2))

    def test_errors(self):
        for _ in self.each():
            with self.assertRaises(pdfutil.PdfError) as cm:
                pdfutil.text(FIX / "password.pdf")
            self.assertEqual(cm.exception.kind, "password")
            with self.assertRaises(pdfutil.PdfError) as cm:
                pdfutil.text(FIX / "truncated.pdf")
            self.assertEqual(cm.exception.kind, "invalid")

    def test_render(self):
        for way in self.each():
            with tempfile.TemporaryDirectory() as d:
                png = pdfutil.render(FIX / "two_pages.pdf", 2, 60, Path(d) / "p2.png")
                self.assertEqual(png.read_bytes()[:4], b"\x89PNG")
                jpgs = pdfutil.render_pages(FIX / "two_pages.pdf", 50, 8, d)
                self.assertEqual(len(jpgs), 2, way)
                self.assertEqual(jpgs[0].read_bytes()[:2], b"\xff\xd8")


if __name__ == "__main__":
    unittest.main()
