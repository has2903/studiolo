"""🔬 Ricerca approfondita: gemma pianifica, cerca sul web, legge le pagine, prende appunti e scrive un rapporto
con le fonti numerate. Tutto il ragionamento gira sul PC; escono solo le ricerche e il download delle pagine.

Passi:
1. piano: 4-6 ricerche diverse che coprono la domanda
2. per ogni ricerca, i risultati migliori (senza doppioni), fino a MAX_PAGES pagine
3. ogni pagina viene letta e gemma ne estrae solo i fatti utili (appunti numerati con la fonte)
4. un giro in più se gli appunti lasciano buchi importanti
5. rapporto finale in streaming, con citazioni [n] e l'elenco delle fonti
"""
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor

import web_tools

MAX_PAGES = 10
PAGE_CHARS = 9000


def _json(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except ValueError:
        return {}


class Research:
    def __init__(self, llm, progress, should_stop, search_kw, max_queries=6, max_pages=MAX_PAGES):
        """llm(messages, json_schema=None, on_text=None) -> testo; progress(dict); should_stop() -> bool."""
        self.llm, self.progress, self.stop, self.search_kw = llm, progress, should_stop, search_kw
        self.max_queries, self.max_pages = max_queries, max_pages
        self.sources = []   # [{n, url, title, notes}]
        self.state = {"phase": "piano", "queries": [], "sources": [], "note": ""}
        self.lock = threading.Lock()

    def _p(self, **kw):
        self.state.update(kw)
        self.state["sources"] = [{"n": s["n"], "url": s["url"], "title": s["title"], "ok": bool(s.get("notes")),
                                  "status": s.get("status", "")} for s in self.sources]
        self.progress(dict(self.state))

    def plan(self, question, context):
        schema = {"type": "object", "properties": {"queries": {"type": "array", "items": {"type": "string"}}},
                  "required": ["queries"]}
        out = self.llm([
            {"role": "system", "content": "Pianifichi una ricerca sul web. Rispondi solo in JSON."},
            {"role": "user", "content": (
                (f"Contesto della conversazione:\n{context}\n\n" if context else "") +
                f"Domanda da approfondire: {question}\n\nScrivi da {min(4, self.max_queries)} a {self.max_queries} ricerche web DIVERSE tra loro (come le scriveresti "
                "in un motore di ricerca, brevi) che insieme coprono tutti gli aspetti della domanda. Metti almeno una "
                "ricerca in inglese se le fonti migliori sono probabilmente in inglese. JSON: {\"queries\": [...]}")}],
            json_schema=schema)
        qs = [q.strip() for q in _json(out).get("queries", []) if isinstance(q, str) and q.strip()]
        return qs[:self.max_queries] or [question]

    def gather(self, queries):
        seen = {s["url"] for s in self.sources}
        for q in queries:
            if self.stop() or len(self.sources) >= self.max_pages:
                break
            self._p(phase="cerco", note=q, queries=self.state["queries"] + [q])
            try:
                res, _ = web_tools.search(q, k=5, **self.search_kw)
            except Exception as e:
                self._p(note=f"ricerca non riuscita: {e}")
                continue
            for r in res[:3]:
                u = r["url"].split("#")[0]
                if u in seen or len(self.sources) >= self.max_pages:
                    continue
                seen.add(u)
                self.sources.append({"n": len(self.sources) + 1, "url": u, "title": r["title"], "snippet": r.get("snippet", ""),
                                     "query": q, "status": "da leggere"})
        self._p()

    def read_all(self, question):
        todo = [s for s in self.sources if s["status"] == "da leggere"]

        def fetch(s):
            if self.stop():
                return
            s["status"] = "scarico…"
            try:
                title, text, _ = web_tools.fetch(s["url"])
                s["title"] = s["title"] or title
                s["text"] = text[:PAGE_CHARS]
                s["status"] = "da leggere bene"
            except Exception as e:
                s["status"] = f"non leggibile ({str(e)[:60]})"
                s["text"] = s.get("snippet", "")
        self._p(phase="scarico le pagine")
        with ThreadPoolExecutor(4) as ex:
            list(ex.map(fetch, todo))
        self._p(phase="leggo")
        for s in todo:      # il modello è uno solo: le pagine si leggono una alla volta
            if self.stop():
                return
            if not s.get("text"):
                continue
            s["status"] = "leggo…"
            self._p(note=s["title"])
            notes = self.llm([
                {"role": "system", "content": "Estrai informazioni da una pagina web per una ricerca. Sii fedele al testo."},
                {"role": "user", "content": (
                    f"Domanda della ricerca: {question}\n\nPagina: {s['title']} ({s['url']})\n---\n{s['text']}\n---\n\n"
                    "Elenca in punti brevi SOLO i fatti, numeri, date e affermazioni di questa pagina utili a rispondere "
                    "alla domanda, in italiano. Non aggiungere nulla che non sia nella pagina. Se la pagina non contiene "
                    "nulla di utile scrivi solo: NIENTE")}])
            notes = (notes or "").strip()
            s["notes"] = "" if notes.upper().startswith("NIENTE") or len(notes) < 15 else notes
            s["status"] = "utile" if s["notes"] else "niente di utile"
            self._p()

    def gaps(self, question):
        schema = {"type": "object", "properties": {"queries": {"type": "array", "items": {"type": "string"}}},
                  "required": ["queries"]}
        out = self.llm([
            {"role": "system", "content": "Valuti se una ricerca è completa. Rispondi solo in JSON."},
            {"role": "user", "content": f"Domanda: {question}\n\nAppunti raccolti finora:\n{self._notes_text()}\n\n"
                                        "Se mancano aspetti IMPORTANTI per rispondere bene, scrivi fino a 3 nuove ricerche web "
                                        "per coprirli; se gli appunti bastano, lista vuota. JSON: {\"queries\": [...]}"}],
            json_schema=schema)
        return [q for q in _json(out).get("queries", []) if isinstance(q, str) and q.strip()][:3]

    def _notes_text(self):
        return "\n\n".join(f"[{s['n']}] {s['title']} — {s['url']}\n{s['notes']}" for s in self.sources if s.get("notes")) or "(nessuno)"

    def report(self, question, context, on_text):
        self._p(phase="scrivo il rapporto", note="")
        useful = [s for s in self.sources if s.get("notes")]
        if not useful:
            on_text("Non ho trovato fonti utili per questa domanda. Prova a riformularla o ad accendere la ricerca con altre parole.")
            return
        self.llm([
            {"role": "system", "content": (
                "Scrivi rapporti di ricerca accurati in italiano, in Markdown. Usa SOLO gli appunti forniti: ogni "
                "affermazione importante va seguita dalla citazione della fonte tra parentesi quadre, es. [2] o [1][4]. "
                "Se le fonti non sono d'accordo, dillo. Se qualcosa non è coperto dagli appunti, dillo invece di inventare.")},
            {"role": "user", "content": (
                (f"Contesto della conversazione:\n{context}\n\n" if context else "") +
                f"Domanda: {question}\n\nAppunti dalle fonti:\n{self._notes_text()}\n\n"
                "Scrivi il rapporto: un riassunto di 2-3 frasi in cima, poi sezioni con titoli (##), tabelle se servono "
                "a confrontare, e una breve conclusione. NON scrivere l'elenco delle fonti: lo aggiunge l'app.")}],
            on_text=on_text)
        on_text("\n\n## Fonti\n" + "\n".join(f"{s['n']}. [{s['title'] or s['url']}]({s['url']})" for s in useful) + "\n")

    def run(self, question, context, on_text):
        qs = self.plan(question, context)
        self._p(phase="cerco", queries=[])
        self.gather(qs)
        self.read_all(question)
        if not self.stop() and len(self.sources) < self.max_pages:
            extra = self.gaps(question)
            if extra:
                self._p(phase="approfondisco", note="; ".join(extra))
                self.gather(extra)
                self.read_all(question)
        if not self.stop():
            self.report(question, context, on_text)
        self._p(phase="fatto" if not self.stop() else "fermata", note="")
