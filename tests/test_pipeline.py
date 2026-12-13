"""La pipeline dei documenti e dei piani con un modello finto: ordine dei passi, materiale passato, casi limite."""
import re
import unittest

from fakes import C, FakeModel, make, run_chat, text_of

SYS = {"role": "system", "content": "sys"}


def user(text, docs=()):
    return {"role": "user", "content": text + "".join(
        f"\n\n📄 **{d['name']}** — documento grande ({d['pages']} pagine): letto a parti" for d in docs)}


class BigDocTest(unittest.TestCase):
    def test_single_big_doc_read_in_parts_then_answer(self):
        h, ev, m = make(ctx=8192)
        d = h.docs.store("libro.pdf", ["parola " * 600] * 40)
        done = run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("Riassumi", [d])],
                                "docs": [{**d, "fresh": True}]})
        self.assertNotIn("error", done)
        starts = [p for k, p in ev if k == "tool_start"]
        self.assertEqual(starts[0]["plan_kind"], "doc")
        n = len(starts[0]["plan"])
        self.assertGreater(n, 1)
        self.assertEqual(len(h.docs.load(d["id"])["map"]), n)
        self.assertEqual(text_of(ev, "R"), "risposta finale")
        # la domanda arriva agli assistenti di lettura, senza la riga dell'allegato
        reads = [u for kind, rid, u in [c for c in m.calls if c[0] == "stream"] if rid.startswith("R:w")]
        self.assertTrue(all("Riassumi" in u and "documento grande" not in u.split("RICHIESTA DELL'UTENTE:")[1] for u in reads))

    def test_followup_uses_map_and_autosearch(self):
        h, ev, m = make(ctx=8192, model=FakeModel(ricerche=["perplexity"], nomi=["GPTQ", "AWQ"]))
        a = h.docs.store("gptq.pdf", ["intro", "GPTQ perplexity 4-bit", "end"])
        b = h.docs.store("awq.pdf", ["intro AWQ", "AWQ perplexity wins", "end"])
        h.docs.save(a["id"], card="## Citazione breve\nFrantar 2022\n## Per la richiesta\nNON DEVE COMPARIRE")
        run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("q1"), {"role": "assistant", "content": "a1"}, user("Chi usa 4 bit?")],
                         "docs": [{**a, "fresh": False}, {**b, "fresh": False}]})
        body_sys = [u for kind, rid, u in [c for c in m.calls if c[0] == "stream"]]
        self.assertTrue(body_sys)
        doc_step = [p for k, p in ev if k == "tool_end" and p.get("presence")]
        self.assertTrue(doc_step, "la ricerca automatica deve dire dove compaiono i nomi")
        self.assertTrue(any("gptq.pdf" in x for x in doc_step[0]["presence"]))

    def test_doc_tools(self):
        h, ev, m = make()
        a = h.docs.store("gptq.pdf", ["intro", "GPTQ perplexity 4-bit", "end"])
        b = h.docs.store("gptq-v2.pdf", ["altro", "x", "y"])
        st = {"stop": False, "doc_objs": [h.docs.load(a["id"]), h.docs.load(b["id"])]}
        r = h._doc_tool("R", "read_document_pages", {"pages": "2"}, st, None)
        self.assertIn("Indica quale documento", r["content"])
        r = h._doc_tool("R", "read_document_pages", {"pages": "2", "document": "gptq.pdf"}, st, None)
        self.assertIn("GPTQ perplexity", r["content"])        # nome esatto prima del nome parziale
        r = h._doc_tool("R", "read_document_pages", {"pages": "99", "document": "gptq.pdf"}, st, None)
        self.assertIn("Pagine non valide", r["content"])
        r = h._doc_tool("R", "search_document", {"query": "perplexity"}, st, None)
        self.assertIn("«gptq.pdf», pag. 2", r["content"])


class PapersTest(unittest.TestCase):
    def test_two_papers_cards_overview_and_answer(self):
        h, ev, m = make(ctx=8192)
        a = h.docs.store("gptq.pdf", ["GPTQ quantization " * 40] * 6)
        b = h.docs.store("awq.pdf", ["AWQ activation aware " * 40] * 30)      # lungo: letto a parti
        done = run_chat(h, ev, {"rid": "R", "model": "m", "tools": ["plan"],
                                "messages": [SYS, user("Confronta i metodi", [a, b])],
                                "docs": [{**a, "fresh": True}, {**b, "fresh": True}]})
        self.assertNotIn("error", done)
        start = next(p for k, p in ev if k == "tool_start")
        self.assertEqual(start["plan_kind"], "papers")
        self.assertEqual(len(start["plan"]), 3)
        ov = text_of(ev, "R:w2")
        self.assertIn("| 1 | Autoregpt 2023 | m / x |", ov)       # citazione dalla scheda, "|" non rompe la tabella
        self.assertIn("Tabella di confronto", ov)
        self.assertIn("pag. 3", ov)
        self.assertNotIn("1:3", ov)
        self.assertIn("pag.", ov)
        self.assertTrue(h.docs.load(a["id"]).get("card"))
        self.assertTrue(h.docs.load(b["id"]).get("map"))
        # la scheda del paper lungo riceve anche la prima pagina (titolo e autori)
        card_req = [u for kind, rid, u in [c for c in m.calls if c[0] == "stream"] if "Compila la SCHEDA" in u and "awq" in u]
        self.assertIn("INIZIO DEL DOCUMENTO", card_req[0])
        self.assertEqual(text_of(ev, "R"), "risposta finale")

    def test_question_on_docs_does_not_plan_but_report_does(self):
        for wants_report, expect_plan in ((False, False), (True, True)):
            fm = FakeModel(impegnativo=wants_report, plan={"goal": "report", "tipo": "documento", "steps": [
                {"title": "Introduzione", "brief": "b", "sezione": True}, {"title": "Risultati", "brief": "b", "sezione": True}]})
            h, ev, m = make(ctx=8192, model=fm)
            a = h.docs.store("a.pdf", ["alpha " * 50] * 3)
            b = h.docs.store("b.pdf", ["beta " * 50] * 3)
            q = "Scrivimi un report di rassegna su questi documenti con categorie, numeri e conclusioni, citando sempre le pagine"
            run_chat(h, ev, {"rid": "R", "model": "m", "tools": ["plan"], "messages": [SYS, user(q, [a, b])],
                             "docs": [{**a, "fresh": True}, {**b, "fresh": True}]})
            plans = [p for k, p in ev if k == "tool_start" and p.get("tool") == "plan" and p.get("plan_kind") in (None, "document")]
            self.assertEqual(bool(plans), expect_plan)
            # il classificatore sa che i documenti sono già letti
            cls = [u for c in m.calls if c[0] == "once" and "impegnativo" in c[1] for u in [c[2]]]
            self.assertIn("documenti allegati già letti", cls[0])
            if expect_plan:
                worker = [u for kind, rid, u in [c for c in m.calls if c[0] == "stream"] if "IL TUO PASSO" in u][0]
                self.assertIn("MATERIALE DAI DOCUMENTI ALLEGATI", worker)
                doc = text_of(ev, "R")
                self.assertTrue(doc.startswith("# Titolo"))
                self.assertIn("## Introduzione", doc)


class DocumentPlanTest(unittest.TestCase):
    def test_review_fixes_only_flagged_sections_and_keeps_order(self):
        review = {"titolo": "Report", "problemi": [{"sezione": 2, "problema": "termine diverso", "correzione": "usa x"},
                                                   {"sezione": 7, "problema": "fuori indice", "correzione": "ignora"}]}
        fm = FakeModel(impegnativo=True, review=review, plan={"goal": "report", "tipo": "documento", "steps": [
            {"title": "Ricerca", "brief": "b", "sezione": False}, {"title": "Intro", "brief": "b", "sezione": True},
            {"title": "Metodo", "brief": "b", "sezione": True}, {"title": "Fine", "brief": "b", "sezione": True}]})
        h, ev, m = make(ctx=8192, model=fm)
        q = "Scrivimi un report tecnico lungo con introduzione, metodo e conclusioni sul filtro di Kalman, almeno duemila parole"
        done = run_chat(h, ev, {"rid": "R", "model": "m", "tools": ["plan"], "messages": [SYS, user(q)]})
        self.assertNotIn("error", done)
        start = next(p for k, p in ev if k == "tool_start")
        self.assertEqual([s["title"] for s in start["plan"]][-2:], ["Controllo di coerenza", "Correzioni e montaggio"])
        doc = text_of(ev, "R")
        self.assertNotIn("## Ricerca", doc)                         # i passi preparatori non finiscono nel testo
        self.assertLess(doc.index("## Intro"), doc.index("## Metodo"))
        self.assertIn("Testo della sezione Metodo. (corretta)", doc)
        self.assertNotIn("Testo della sezione Intro. (corretta)", doc)
        self.assertNotIn("risposta finale", doc)                    # niente riscrittura del documento


class StopTest(unittest.TestCase):
    def test_stop_during_papers(self):
        h, ev, m = make(ctx=8192)
        a = h.docs.store("a.pdf", ["alpha " * 50] * 3)
        b = h.docs.store("b.pdf", ["beta " * 50] * 3)
        orig = m.stream

        def stopping(hh, rid, body, st):
            st["stop"] = True
            return orig(hh, rid, body, st)
        m.stream = stopping
        done = run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("Confronta", [a, b])],
                                "docs": [{**a, "fresh": True}, {**b, "fresh": True}]})
        self.assertTrue(done.get("stopped"))
        self.assertEqual(next(p for k, p in ev if k == "tool_end")["code"], 1)


class PlanStepsKeepTheRequest(unittest.TestCase):
    def test_every_step_sees_the_users_exact_words(self):
        fm = FakeModel(impegnativo=True, plan={"goal": "un foglio di calcolo", "tipo": "lavoro", "steps": [
            {"title": "Prototipo", "brief": "scrivi il codice"}, {"title": "Test", "brief": "provalo"}]})
        h, ev, m = make(ctx=8192, model=fm)
        q = "Scrivi una classe Sheet con i metodi set(cell, text) e get(cell), errori #DIV/0! e #CYCLE!"
        run_chat(h, ev, {"rid": "R", "model": "m", "tools": ["plan"], "messages": [SYS, user(q)]})
        steps = [u for k, rid, u in m.calls if k == "stream" and "IL TUO PASSO" in u]
        self.assertEqual(len(steps), 2)
        for u in steps:
            self.assertIn("RICHIESTA DELL'UTENTE", u)
            self.assertIn("set(cell, text) e get(cell)", u)


if __name__ == "__main__":
    unittest.main()


class EnglishTest(unittest.TestCase):
    def test_english_interface_titles_and_worker_language(self):
        h, ev, m = make(ctx=8192)
        h.settings["ui_lang"] = "en"
        a = h.docs.store("a.pdf", ["alpha " * 50] * 3)
        b = h.docs.store("b.pdf", ["beta " * 50] * 3)
        run_chat(h, ev, {"rid": "R", "model": "m", "tools": [], "messages": [SYS, user("Compare them", [a, b])],
                         "docs": [{**a, "fresh": True}, {**b, "fresh": True}]})
        start = next(p for k, p in ev if k == "tool_start" and p.get("plan_kind") == "papers")
        self.assertEqual(start["title"], "Study of 2 documents")
        self.assertEqual([p["title"] for p in start["plan"]], ["Card: a.pdf", "Card: b.pdf", "Classification and comparison"])
        self.assertEqual(start["plan"][0]["doc"], "a.pdf")
        cards = [u for kind, rid, u in [c for c in m.calls if c[0] == "stream"] if "Compila la SCHEDA" in u]
        self.assertTrue(cards and all("Write your output in English" in u for u in cards))
        h.settings["ui_lang"] = "it"
        self.assertEqual(h.ui("Studio di {n} documenti", n=3), "Studio di 3 documenti")

    def test_english_question_gets_explicit_language_rule(self):
        for q, want in [("Which models does each paper evaluate on, and which ones appear in more than one?", True),
                        ("Quali modelli usa ciascun documento e quali compaiono in più di uno?", False)]:
            h, ev, m = make()
            a = h.docs.store("a.pdf", ["alpha " * 50] * 3)
            h.docs.save(a["id"], map=[{"from": 1, "to": 3, "summary": "alpha"}])
            run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("q0"), {"role": "assistant", "content": "a"},
                                                                     user(q)], "docs": [{**a, "fresh": False}]})
            system = [msgs for rid, msgs in m.bodies if rid == "R"][-1][0]["content"]
            self.assertEqual("THE USER WRITES IN ENGLISH" in system, want)

    def test_engine_status_in_english(self):
        h, _, _ = make()
        h.settings["ui_lang"] = "en"
        self.assertEqual(h._engine_text("Ollama 0.13.1 (già attivo) · Alpaca chiusa"), "Ollama 0.13.1 (already running) · Alpaca closed")
        h.settings["ui_lang"] = "it"
        self.assertEqual(h._engine_text("Ollama 0.13.1 avviato"), "Ollama 0.13.1 avviato")

    def test_english_cards_and_overview(self):
        class EnglishCards(FakeModel):
            def stream(self, h, rid, body, st):
                u = body["messages"][-1]["content"]
                if "Compila la SCHEDA" in u:
                    self.calls.append(("stream", rid, u))
                    name = re.search(r"Il tuo è il documento \d+: «([^»]+)»", u).group(1)
                    t = (f"## Reference\nPaper {name}\n## Short citation\nZhang et al. 2025 (or BAQ 2025)\n## Method\nHessian\n"
                         "## Main results\n- 2 bit (p. 7)\n## For the request\nmaterial (p. 2)")
                    h.send("delta", rid=rid, content=t, thinking="")
                    return t, [], {}
                return super().stream(h, rid, body, st)
        h, ev, m = make(ctx=8192, model=EnglishCards())
        h.settings["ui_lang"] = "en"
        a = h.docs.store("a.pdf", ["alpha " * 50] * 3)
        b = h.docs.store("b.pdf", ["beta " * 50] * 3)
        run_chat(h, ev, {"rid": "R", "model": "m", "tools": [], "messages": [SYS, user("Compare them", [a, b])],
                         "docs": [{**a, "fresh": True}, {**b, "fresh": True}]})
        prompt = next(u for kind, rid, u in [c for c in m.calls if c[0] == "stream"] if "Compila la SCHEDA" in u)
        self.assertIn("## Short citation", prompt)
        self.assertNotIn("## Citazione breve", prompt)
        self.assertIn("(p. N)", prompt)
        ov = text_of(ev, "R:w2")
        for it in ("Tabella di confronto", "Risultati principali", "Documento", "concordano", "pag."):
            self.assertNotIn(it, ov)
        self.assertIn("### Comparison table", ov)
        self.assertIn("Zhang et al. 2025", ov)
        self.assertNotIn("(or BAQ", ov)
        self.assertEqual(h._card_field(h.docs.load(a["id"])["card"], "Metodo"), "Hessian")   # titoli inglesi riconosciuti


class PremiseTest(unittest.TestCase):
    def _ask(self, premesse):
        fm = FakeModel(ricerche=["events"], nomi=[])
        fm.premesse = {"documenti": premesse}
        h, ev, m = make(ctx=8192, model=fm)
        a = h.docs.store("kambale.pdf", ["event camera pseudo-frames", "x"])
        b = h.docs.store("lunghi.pdf", ["EuroSAT RGB images", "SNN"])
        h.docs.save(a["id"], card="## Citazione breve\nKambale 2022\n## Dati e setup\nevent camera")
        h.docs.save(b["id"], card="## Citazione breve\nLunghi 2023\n## Dati e setup\nEuroSAT RGB (pag. 6)")
        run_chat(h, ev, {"rid": "R", "model": "m", "messages": [SYS, user("q1"), {"role": "assistant", "content": "a1"},
                                                                 user("Quale dei due sfrutta meglio il sensore a eventi?")],
                         "docs": [{**a, "fresh": False}, {**b, "fresh": False}]})
        return [u for kind, rid, u in [c for c in m.calls if c[0] == "stream"]][-1], m

    def test_wrong_premise_is_flagged_last(self):
        u, m = self._ask([{"documento": "lunghi.pdf", "secondo_la_scheda": "EuroSAT", "la_domanda_presume": "usa il sensore",
                           "coerente": False, "correzione": "Lunghi usa immagini EuroSAT, non un sensore a eventi (pag. 6)."}])
        self.assertTrue(any(c[0] == "once" and "coerente" in c[1] and "EuroSAT RGB" in c[2] for c in m.calls))
        self.assertIn("PREMESSA SBAGLIATA", u)
        self.assertIn("non un sensore a eventi", u)
        self.assertGreater(u.rindex("PREMESSA SBAGLIATA"), u.rindex("Sono estratti brevi"))

    def test_consistent_premises_add_nothing(self):
        u, _ = self._ask([{"documento": "kambale.pdf", "secondo_la_scheda": "event camera", "la_domanda_presume": "usa il sensore",
                           "coerente": True, "correzione": ""}])
        self.assertNotIn("PREMESSA SBAGLIATA", u)


class PlanStepsPassFiles(unittest.TestCase):
    def test_made_files(self):
        import studiolo
        msgs = [{"role": "tool", "content": "Immagine generata...\nFile dell'immagine: /d/images/img-1.png (per metterla ...)"},
                {"role": "tool", "content": "exit code 0\n[File creati, che l'utente vede ...: a.pptx (percorso, leggibile da run_python: /d/outputs/x/a.pptx)]"},
                {"role": "assistant", "content": "File dell'immagine: /non/conta.png"}]
        self.assertEqual(studiolo.made_files(msgs), ["/d/images/img-1.png", "/d/outputs/x/a.pptx"])
