"""File di dati allegati: anteprima dei dati grezzi con pandas (o con csv se pandas manca) e testo per gemma."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import fakes  # noqa: F401
import datafile
import pylibs
import studiolo

CSV = "tempo;forza;nota\n0;1,5;inizio\n1;2,25;\n2;;picco|alto\n"


def with_pandas():
    for py in (studiolo.default_python(), "/home/has/micromamba/envs/vision/bin/python"):
        if Path(py).exists() and "pandas" not in pylibs.probe(py).get("missing", ["pandas"]) and \
                "openpyxl" not in pylibs.probe(py).get("missing", ["openpyxl"]):
            return py
    return None


class Preview(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def test_csv_without_pandas(self):
        p = datafile.store(self.dir, "misure.csv", CSV.encode())
        info = datafile.preview(p, "/usr/bin/python3")
        if "error" in info:
            self.skipTest(info["error"])
        self.assertEqual(info["rows"], 3)
        self.assertEqual([c["name"] for c in info["columns"]], ["tempo", "forza", "nota"])

    @unittest.skipUnless(with_pandas(), "serve un Python con pandas e openpyxl")
    def test_csv_and_excel_with_pandas(self):
        py = with_pandas()
        p = datafile.store(self.dir, "misure.csv", CSV.encode())
        info = datafile.preview(p, py)
        self.assertEqual(info["rows"], 3)
        self.assertEqual(info["missing"], {"forza": 1, "nota": 1})
        text = datafile.describe("misure.csv", p, info)
        self.assertIn(str(p), text)
        self.assertIn("picco\\|alto", text)                   # la barra non rompe la tabella
        x = Path(self.dir) / "libro.xlsx"
        subprocess.run([py, "-c", "import pandas as pd, sys; w = pd.ExcelWriter(sys.argv[1]);"
                        "pd.DataFrame({'a': [1, 2]}).to_excel(w, sheet_name='Uno', index=False);"
                        "pd.DataFrame({'b': [3]}).to_excel(w, sheet_name='Due', index=False); w.close()", str(x)], check=True)
        info = datafile.preview(x, py)
        self.assertEqual((info["rows"], info["sheets"]), (2, ["Uno", "Due"]))
        self.assertIn("fogli: Uno, Due", datafile.describe("libro.xlsx", x, info))

    def test_excel_without_pandas_asks_for_libraries(self):
        p = datafile.store(self.dir, "libro.xlsx", b"PK")
        if "pandas" not in pylibs.probe("/usr/bin/python3").get("missing", []):
            self.skipTest("il Python di sistema ha pandas")
        self.assertEqual(datafile.preview(p, "/usr/bin/python3"), {"error": "pandas"})

    def test_store_keeps_a_safe_name(self):
        p = datafile.store(self.dir, "../../dati strani?.csv", b"x")
        self.assertEqual(p.name, "dati strani_.csv")
        self.assertTrue(str(p).startswith(self.dir))


class ReadableFolderTest(unittest.TestCase):
    def test_folder_named_by_date_and_file(self):
        import tempfile
        d = tempfile.mkdtemp()
        a = datafile.store(d, "relazione.pdf", b"x")
        b = datafile.store(d, "relazione.pdf", b"y")
        self.assertRegex(a.parent.name, r"^\d{4}-\d\d-\d\d relazione\.pdf$")
        self.assertEqual(b.parent.name, a.parent.name + " (2)")
        self.assertEqual(a.read_bytes(), b"x")


if __name__ == "__main__":
    unittest.main()
