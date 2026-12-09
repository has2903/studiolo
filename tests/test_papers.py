"""Riordinare articoli: schede dei PDF, doppioni, spostamenti controllati e annullabili, strumenti dell'agente."""
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path

import fakes
import agent_tools
import papers

FIX = Path(__file__).parent / "fixtures" / "papers"


class Scan(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        shutil.copytree(FIX, self.dir / "articoli")
        shutil.copy(FIX / "tro2019.pdf", self.dir / "articoli" / "tro2019 (2).pdf")

    def test_titles_ids_and_duplicates(self):
        entries, dups = papers.scan(self.dir / "articoli", self.dir)
        by = {Path(e["path"]).name: e for e in entries}
        self.assertEqual(by["scaricato (1).pdf"]["title"], "Attention Is All You Need for Robotic Grasping",
                         f"pdftotext: {shutil.which('pdftotext')}; inizio della pagina: " + repr(by["scaricato (1).pdf"].get("start")))
        self.assertEqual((by["scaricato (1).pdf"]["arxiv"], by["scaricato (1).pdf"]["year"]), ("2105.01234", "2021"))
        # titolo dei metadati inutile ("Microsoft Word - …"): si prende dalla prima pagina, saltando la rivista
        self.assertEqual(by["copia di tro.pdf"]["title"], "Optimal Torque Control of Serial Manipulators")
        self.assertEqual(by["tro2019.pdf"]["doi"], "10.1109/TRO.2019.2912345")
        whys = {g["why"]: sorted(Path(f).name for f in g["files"]) for g in dups}
        self.assertEqual(whys["file identici"], ["tro2019 (2).pdf", "tro2019.pdf"])
        self.assertEqual(len(whys["stesso DOI"]), 3)
        self.assertTrue(by["tro2019.pdf"]["path"].startswith("articoli/"))
        self.assertIn("DOPPIONI", papers.report(entries, dups))

    def test_moves_are_checked_and_undoable(self):
        root = str(self.dir)
        with self.assertRaises(agent_tools.AgentError):
            papers.plan_moves(root, [("articoli/tro2019.pdf", "../fuori.pdf")])
        with self.assertRaises(agent_tools.AgentError):          # non sovrascrive
            papers.plan_moves(root, [("articoli/tro2019.pdf", "articoli/copia di tro.pdf")])
        with self.assertRaises(agent_tools.AgentError):          # lo stesso file in due posti
            papers.plan_moves(root, [("articoli/tro2019.pdf", "Doppioni/tro2019.pdf"), ("articoli/tro2019.pdf", "Smith.pdf")])
        with self.assertRaises(agent_tools.AgentError):          # due file sullo stesso nome
            papers.plan_moves(root, [("articoli/tro2019.pdf", "x.pdf"), ("articoli/copia di tro.pdf", "x.pdf")])
        pairs = papers.plan_moves(root, [("articoli/tro2019 (2).pdf", "articoli/Doppioni/tro2019 (2).pdf"),
                                         ("articoli/tro2019.pdf", "articoli/Smith 2019 - Optimal Torque Control.pdf")])
        papers.apply_moves(pairs)
        self.assertTrue((self.dir / "articoli/Doppioni/tro2019 (2).pdf").exists())
        self.assertFalse((self.dir / "articoli/tro2019.pdf").exists())
        papers.undo_moves(pairs)
        self.assertTrue((self.dir / "articoli/tro2019.pdf").exists())
        self.assertTrue((self.dir / "articoli/tro2019 (2).pdf").exists())


class AgentTools(unittest.TestCase):
    """Gli strumenti come li chiama gemma: scan_papers libero, move_files con conferma."""

    def test_scan_then_move_with_approval(self):
        d = Path(tempfile.mkdtemp())
        shutil.copytree(FIX, d / "p")
        h, events, _ = fakes.make()
        st = {"stop": False, "workdir": str(d)}
        r = h._agent_call("r", "scan_papers", {"path": "p"}, st)
        self.assertIn("Optimal Torque Control", r["content"])

        def approve():
            while "approve" not in st:
                time.sleep(0.01)
            st["approve"]["answer"] = {"choice": "yes"}
            st["approve"]["event"].set()
        threading.Thread(target=approve).start()
        r = h._agent_call("r", "move_files", {"moves": [{"from": "p/tro2019.pdf", "to": "p/Smith 2019.pdf"}]}, st)
        self.assertIn("1 file", r["content"])
        self.assertTrue((d / "p/Smith 2019.pdf").exists())
        end = [p for k, p in events if k == "tool_end"][-1]
        self.assertEqual(end["moves"], [("p/tro2019.pdf", "p/Smith 2019.pdf")])
        start = [p for k, p in events if k == "tool_start" and p.get("approve")][-1]
        self.assertIn("p/tro2019.pdf  →  p/Smith 2019.pdf", start["preview"])
        h.do_agent_undo({"workdir": str(d), "moves": end["moves"]})
        self.assertTrue((d / "p/tro2019.pdf").exists())


if __name__ == "__main__":
    unittest.main()
