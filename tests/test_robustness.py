"""Robustezza della pipeline dei documenti: errori del modello, risposte senza senso, stop a metà, documenti strani.
Ogni prova controlla che la chat finisca sempre (evento "done"), senza eccezioni, e con un messaggio sensato."""
import base64
import json
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from fakes import C, FakeModel, make, run_chat, text_of

docmod = C.docmod
SYS = {"role": "system", "content": "sys"}


def user(text, docs=()):
    return {"role": "user", "content": text + "".join(
        f"\n\n📄 **{d['name']}** — documento grande ({d['pages']} pagine): letto a parti" for d in docs)}


class Faulty(FakeModel):
    """FakeModel che sbaglia a comando: fail_stream(u) / fail_once(schema, u) decidono quando alzare un errore o
    restituire spazzatura."""

    def __init__(self, fail_stream=None, junk_once=None, raise_once=None, **kw):
        super().__init__(**kw)
        self.fail_stream, self.junk_once, self.raise_once = fail_stream, junk_once, raise_once

    def stream(self, h, rid, body, st):
        u = body["messages"][-1]["content"]
        if self.fail_stream and self.fail_stream(u):
            self.calls.append(("stream-fail", rid, u))
            raise ConnectionError("motore caduto")
        return super().stream(h, rid, body, st)

    def once(self, h, model, messages, st, schema=None, on_text=None):
        s = json.dumps(schema or {})
        if self.raise_once and self.raise_once(s):
            raise TimeoutError("troppo lento")
        if self.junk_once and self.junk_once(s):
            self.calls.append(("once-junk", s, messages[-1]["content"]))
            return "non è JSON {{{"
        return super().once(h, model, messages, st, schema, on_text)


def two_docs(h, n=2, pages=3):
    return [h.docs.store(f"p{i}.pdf", [f"documento {i} pagina {k} " * 40 for k in range(pages)]) for i in range(n)]


def fresh_chat(h, ev, docs, q="Confrontali", rid="R"):
    return run_chat(h, ev, {"rid": rid, "model": "m", "messages": [SYS, user(q, docs)],
                            "docs": [{**d, "fresh": True} for d in docs]})


class ModelFailures(unittest.TestCase):
    def test_card_stream_crashes_for_one_paper(self):
        m = Faulty(fail_stream=lambda u: "Compila la SCHEDA" in u and "«p1.pdf»" in u)
        h, ev, _ = make(model=m)
        docs = two_docs(h, 3)
        done = fresh_chat(h, ev, docs)
        self.assertNotIn("error", done)
        prog = [p for k, p in ev if k == "plan_progress" and p.get("status") in ("done", "error")]
        self.assertEqual([p["status"] for p in prog[:3]], ["done", "error", "done"])
        self.assertTrue(h.docs.load(docs[0]["id"]).get("card"))
        self.assertFalse(h.docs.load(docs[1]["id"]).get("card"))
        self.assertEqual(text_of(ev, "R"), "risposta finale")

    def test_every_stream_fails(self):
        h, ev, _ = make(model=Faulty(fail_stream=lambda u: True))
        done = fresh_chat(h, ev, two_docs(h))
        self.assertTrue(done)                       # finisce comunque, con un errore leggibile
        self.assertTrue(done.get("error") or text_of(ev, "R") is not None)

    def test_classification_returns_junk(self):
        h, ev, m = make(model=Faulty(junk_once=lambda s: "categorie" in s))
        done = fresh_chat(h, ev, two_docs(h))
        self.assertNotIn("error", done)
        ov = text_of(ev, "R:w2")
        self.assertTrue(ov.strip())                 # un messaggio, non il vuoto
        self.assertEqual(text_of(ev, "R"), "risposta finale")

    def test_classification_times_out(self):
        h, ev, _ = make(model=Faulty(raise_once=lambda s: "categorie" in s))
        done = fresh_chat(h, ev, two_docs(h))
        self.assertNotIn("error", done)
        self.assertIn("non riuscito", text_of(ev, "R:w2").lower())

    def test_card_without_headings(self):
        class NoHeadings(FakeModel):
            def stream(self, h, rid, body, st):
                u = body["messages"][-1]["content"]
                if "Compila la SCHEDA" in u:
                    self.calls.append(("stream", rid, u))
                    h.send("delta", rid=rid, content="boh", thinking="")
                    return "boh", [], {}
                return super().stream(h, rid, body, st)
        h, ev, _ = make(model=NoHeadings())
        done = fresh_chat(h, ev, two_docs(h))
        self.assertNotIn("error", done)
        self.assertEqual(text_of(ev, "R"), "risposta finale")

    def test_followup_search_and_premise_steps_fail(self):
        m = Faulty(raise_once=lambda s: "ricerche" in s or "coerente" in s)
        h, ev, _ = make(model=m)
        docs = two_docs(h)
        for d in docs:
            h.docs.save(d["id"], card="## Citazione breve\nX 2020\n## Dati e setup\ndati")
        done = run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("q1"), {"role": "assistant", "content": "a"},
                                                                         user("E quindi?")],
                                "docs": [{**d, "fresh": False} for d in docs]})
        self.assertNotIn("error", done)
        self.assertEqual(text_of(ev, "R"), "risposta finale")

    def test_premise_check_returns_junk(self):
        h, ev, _ = make(model=Faulty(junk_once=lambda s: "coerente" in s))
        docs = two_docs(h)
        for d in docs:
            h.docs.save(d["id"], card="## Citazione breve\nX 2020\n## Dati e setup\ndati")
        done = run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("q1"), {"role": "assistant", "content": "a"},
                                                                         user("Quale dei due è migliore?")],
                                "docs": [{**d, "fresh": False} for d in docs]})
        self.assertNotIn("error", done)


class StopAndLimits(unittest.TestCase):
    def test_stop_after_first_card(self):
        class StopAfterOne(FakeModel):
            def stream(self, h, rid, body, st):
                out = super().stream(h, rid, body, st)
                if "Compila la SCHEDA" in body["messages"][-1]["content"]:
                    st["stop"] = True
                return out
        m = StopAfterOne()
        h, ev, _ = make(model=m)
        done = fresh_chat(h, ev, two_docs(h, 4))
        self.assertTrue(done.get("stopped"))
        cards = [c for c in m.calls if c[0] == "stream" and "Compila la SCHEDA" in c[2]]
        self.assertEqual(len(cards), 1)              # niente lavoro dopo lo stop

    def test_many_documents_fit_the_budget(self):
        h, ev, m = make(ctx=8192)
        docs = two_docs(h, 9, pages=4)
        done = fresh_chat(h, ev, docs)
        self.assertNotIn("error", done)
        start = next(p for k, p in ev if k == "tool_start" and p.get("plan_kind") == "papers")
        self.assertEqual(len(start["plan"]), 10)
        final = [c for c in m.calls if c[0] == "stream" and c[1] == "R"]
        self.assertTrue(final)

    def test_same_document_attached_twice(self):
        h, ev, m = make()
        d = two_docs(h, 1)[0]
        done = run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("Riassumi", [d, d])],
                                "docs": [{**d, "fresh": True}, {**d, "fresh": True}]})
        self.assertNotIn("error", done)
        self.assertFalse([p for k, p in ev if k == "tool_start" and p.get("plan_kind") == "papers"],
                         "lo stesso documento due volte non è uno studio di due paper")

    def test_document_deleted_from_store(self):
        h, ev, _ = make()
        d = two_docs(h, 1)[0]
        (h.docs.dir / f"{d['id']}.json").unlink()
        done = run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("Riassumi", [d])], "docs": [{**d, "fresh": True}]})
        self.assertNotIn("error", done)

    def test_corrupt_document_file(self):
        h, ev, _ = make()
        d = two_docs(h, 1)[0]
        (h.docs.dir / f"{d['id']}.json").write_text("{rotto")
        self.assertIsNone(h.docs.load(d["id"]))
        done = run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("Riassumi", [d])], "docs": [{**d, "fresh": True}]})
        self.assertNotIn("error", done)

    def test_bad_document_id_from_page(self):
        h, ev, _ = make()
        done = run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("Ciao")],
                                "docs": [{"id": "../../etc/passwd", "name": "x", "pages": 1, "fresh": True}]})
        self.assertNotIn("error", done)


class StrangeDocuments(unittest.TestCase):
    def test_scanned_pdf_without_text(self):
        h, ev, _ = make()
        d = h.docs.store("scan.pdf", [""] * 30)
        done = run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("Riassumi", [d])], "docs": [{**d, "fresh": True}]})
        self.assertNotIn("error", done)

    def test_one_enormous_page(self):
        pages = ["x " * 300000]                     # una "pagina" di 600k caratteri (es. testo senza salti di pagina)
        parts = docmod.chunks(pages, 20000)
        self.assertEqual(parts, [(1, 1)])
        doc = {"pages": pages}
        self.assertLess(len(docmod.page_text(doc, 1, 1, limit=20000)), 700000)

    def test_text_file_without_paragraphs(self):
        pages = docmod.split_text_pages("parola " * 200000)
        self.assertGreater(len(pages), 50)
        self.assertTrue(all(len(p) <= 3500 * 1.6 for p in pages))

    def test_page_specs(self):
        P = docmod.parse_pages
        self.assertEqual(P("3", 10), [(3, 3)])
        self.assertEqual(P("5-2", 10), [(2, 5)])
        self.assertEqual(P("0", 10), [])
        self.assertEqual(P("abc", 10), [])
        self.assertEqual(P("1-1000", 10), [(1, 10)])
        self.assertEqual(P("9-12", 10), [(9, 10)])
        self.assertEqual(P("11", 10), [])

    def test_strange_names_and_queries(self):
        h, ev, _ = make()
        a = h.docs.store("a(b)[c]*?.pdf", ["intro", "Loihi è un chip", "fine"])
        b = h.docs.store("«altro» documento.pdf", ["niente", "x", "y"])
        st = {"stop": False, "doc_objs": [h.docs.load(a["id"]), h.docs.load(b["id"])]}
        r = h._doc_tool("R", "read_document_pages", {"pages": "2", "document": "a(b)[c]*?.pdf"}, st, None)
        self.assertIn("Loihi", r["content"])
        for q in ["", "   ", "il la di", "((([[[", "*" * 500]:
            r = h._doc_tool("R", "search_document", {"query": q}, st, None)
            self.assertIsInstance(r["content"], str)
        r = h._doc_tool("R", "read_document_pages", {"pages": "abc", "document": "a(b)[c]*?.pdf"}, st, None)
        self.assertIsInstance(r["content"], str)
        r = h._doc_tool("R", "read_document_pages", {"pages": "2", "document": "inesistente.pdf"}, st, None)
        self.assertIsInstance(r["content"], str)

    def test_search_odd_text(self):
        doc = {"pages": ["", "ÀÉÎ ŒŸ — “virgolette” 𝛼𝛽 ​ zero-width", "日本語のテキスト", "x" * 10]}
        for q in ["virgolette", "日本語", "𝛼", "", "zero"]:
            self.assertIsInstance(docmod.search(doc, q), list)
        self.assertIsInstance(docmod.names(doc, 10), list)
        self.assertIsInstance(docmod.shared_names([doc, doc]), dict)


def gs_pdf(out, ps, *extra):
    """Un PDF vero, scritto da Ghostscript a partire da PostScript."""
    subprocess.run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite", *extra, f"-sOutputFile={out}", "-c", ps],
                   check=True, capture_output=True, timeout=60)
    return Path(out).read_bytes()


def page_ps(lines):
    return " ".join(f"/Helvetica findfont 14 scalefont setfont 72 {720 - 20 * i} moveto ({t}) show" for i, t in enumerate(lines)) + " showpage"


@unittest.skipUnless(shutil.which("pdftotext") and shutil.which("gs"), "servono poppler-utils e ghostscript")
class RealPdfFiles(unittest.TestCase):
    """PDF veri passati per do_pdf_text, come quando l'utente li trascina nella chat."""

    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp(prefix="studiolo-pdf-test-"))
        d = cls.dir
        two = page_ps(["Pagina uno: Loihi usa 128 core neuromorfici."]) + " " + page_ps(["Pagina due: risultati a 4 bit."])
        cls.good = gs_pdf(d / "good.pdf", two)
        cls.locked = gs_pdf(d / "locked.pdf", two, "-sOwnerPassword=own", "-sUserPassword=segreta")
        cls.blank = gs_pdf(d / "blank.pdf", "showpage showpage")
        if shutil.which("magick"):          # una pagina "scansionata": solo un'immagine con del testo dentro
            subprocess.run(["magick", "-size", "1240x400", "xc:white", "-pointsize", "48", "-annotate", "+60+200",
                            "Scanned page about spiking networks", d / "scan.png"], check=True, timeout=60)
            subprocess.run(["magick", d / "scan.png", d / "scan.pdf"], check=True, timeout=60)
            cls.scan = (d / "scan.pdf").read_bytes()
        else:
            cls.scan = None

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def pdf(self, data, name="x.pdf", timeout=120):
        h, ev, _ = make()
        h.do_pdf_text({"name": name, "data": base64.b64encode(data).decode()})
        t = time.time()
        while not any(k in ("pdf_text", "pdf_images") for k, _ in ev):
            if time.time() - t > timeout:
                raise TimeoutError("nessuna risposta per il PDF")
            time.sleep(0.05)
        k, p = next((k, p) for k, p in ev if k in ("pdf_text", "pdf_images"))
        return h, k, p

    def test_good_pdf_keeps_page_numbers(self):
        h, k, p = self.pdf(self.good)
        self.assertEqual(k, "pdf_text")
        self.assertFalse(p.get("error"))
        doc = h.docs.load(p["doc"]["id"])
        self.assertIn("Loihi", doc["pages"][0])
        self.assertIn("4 bit", doc["pages"][1])

    def test_empty_file(self):
        _, k, p = self.pdf(b"", "vuoto.pdf")
        self.assertEqual(p.get("error"), "vuoto.pdf non sembra un PDF valido, o è danneggiato.")

    def test_not_a_pdf(self):
        _, k, p = self.pdf(b"<html>non sono un pdf</html>" * 50, "finto.pdf")
        self.assertIn("non sembra un PDF valido", p.get("error", ""))
        self.assertNotIn("Syntax Error", p.get("error", ""))

    def test_truncated_pdf(self):
        _, k, p = self.pdf(self.good[: len(self.good) // 2])
        self.assertTrue(p.get("error") or p.get("text") or p.get("doc") or k == "pdf_images", p)

    def test_password_protected(self):
        _, k, p = self.pdf(self.locked, "protetto.pdf")
        self.assertEqual(k, "pdf_text")
        self.assertIn("protetto da password", p.get("error", ""))

    def test_blank_pages(self):
        _, k, p = self.pdf(self.blank, "bianco.pdf")
        self.assertTrue(p.get("error") or k == "pdf_images", p)

    @unittest.skipUnless(shutil.which("tesseract") and shutil.which("magick"), "serve tesseract")
    def test_scanned_pdf_is_read_with_ocr(self):
        h, k, p = self.pdf(self.scan, "scansione.pdf")
        self.assertEqual(k, "pdf_text")
        self.assertIn("spiking", (p.get("text") or " ".join(h.docs.load(p["doc"]["id"])["pages"])).lower())


class BrokenToolCall(unittest.TestCase):
    def test_malformed_tool_call_is_retried(self):
        class M(FakeModel):
            n = 0

            def stream(self, h, rid, body, st):
                M.n += 1
                if M.n == 1:
                    raise RuntimeError('HTTP 500: {"error":"invalid arguments in call to tool \\"write_file\\": invalid character"}')
                self.last = body["messages"][-1]["content"]
                return super().stream(h, rid, body, st)
        m = M()
        h, ev, _ = make(model=m)
        done = run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("scrivi un file")]})
        self.assertNotIn("error", done)
        self.assertIn("non erano JSON valido", m.last)
        self.assertEqual(text_of(ev, "R"), "risposta finale")

    def test_other_errors_still_fail(self):
        class M(FakeModel):
            def stream(self, h, rid, body, st):
                raise RuntimeError("HTTP 500: qualcos'altro")
        h, ev, _ = make(model=M())
        done = run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("ciao")]})
        self.assertIn("qualcos'altro", done.get("error", ""))


class AgentRechecks(unittest.TestCase):
    def run_script(self, script):
        class M(FakeModel):
            def stream(self, h, rid, body, st):
                self.seen = getattr(self, "seen", []) + [body["messages"][-1].get("content", "")]
                names = script.pop(0) if script else []
                calls = [{"function": {"name": n, "arguments": {"path": "a.py", "command": "python3 t.py"}}} for n in names]
                h.send("delta", rid=rid, content="fatto" if not calls else "", thinking="")
                return ("fatto" if not calls else ""), calls, {}
        m = M()
        h, ev, _ = make(model=m)
        h._tool_call = lambda rid, call, st, body: {"role": "tool", "tool_name": call["function"]["name"], "content": "ok"}
        run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("sistema il codice")]})
        return m.seen

    def test_edit_after_last_run_gets_a_recheck(self):
        seen = self.run_script([["run_command"], ["edit_file"], [], ["run_command"], []])
        self.assertTrue(any("riesegui gli stessi test" in x for x in seen))
        self.assertEqual(sum("riesegui gli stessi test" in x for x in seen), 1)

    def test_no_recheck_when_tests_ran_last(self):
        seen = self.run_script([["edit_file"], ["run_command"], []])
        self.assertFalse(any("riesegui gli stessi test" in x for x in seen))


if __name__ == "__main__":
    unittest.main()
