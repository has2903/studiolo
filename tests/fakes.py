"""Finestra finta e modello finto per provare la logica senza GTK visibile, senza Ollama e senza GPU."""
import json
import re
import sys
import tempfile
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import studiolo as C  # noqa: E402

# le prove non scrivono mai nella cartella dei dati vera (allegati, chat, impostazioni, categorie)
_TMP_DATA = Path(tempfile.mkdtemp(prefix="studiolo-test-data-"))
C.DATA = _TMP_DATA
C.CHATS = _TMP_DATA / "chats"
C.SETTINGS_FILE = _TMP_DATA / "settings.json"
C.Studio.GROUPS_FILE = _TMP_DATA / "groups.json"

W = C.Window


class FakeWindow:
    """I metodi di Window legati a un oggetto qualunque: niente finestra, niente motore."""

    def __getattr__(self, n):
        f = W.__dict__.get(n) or getattr(W, n)
        if isinstance(W.__dict__.get(n), staticmethod):
            return f
        return types.MethodType(f, self) if callable(f) else f


class FakeModel:
    """Risponde in base al tipo di richiesta, come farebbe gemma ma in modo prevedibile. Registra le chiamate."""

    def __init__(self, impegnativo=False, plan=None, ricerche=("perplexity",), nomi=("GPTQ",), review=None):
        self.calls = []
        self.impegnativo, self.plan_json, self.ricerche, self.nomi = impegnativo, plan, list(ricerche), list(nomi)
        self.review = review or {"titolo": "Titolo", "problemi": []}
        self.premesse = {"documenti": []}

    def stream(self, h, rid, body, st):
        u = body["messages"][-1]["content"]
        self.calls.append(("stream", rid, u))
        self.bodies = getattr(self, "bodies", []) + [(rid, json.loads(json.dumps(body["messages"], default=str)))]
        if "Compila la SCHEDA" in u:
            name = re.search(r"Il tuo è il documento \d+: «([^»]+)»", u).group(1)
            t = (f"## Riferimento\nPaper {name}\n## Citazione breve\nAutore{name[:3]} 2023\n## Metodo\nmetodo\n"
                 "## Risultati principali\n- 4 bit perde 0.1 (pag. 3)\n## Per la richiesta\nmateriale (pag. 2)")
        elif "Scrivi esattamente queste due sezioni" in u:
            t = "## Contenuto\nriassunto (pag. 1)\n## Per la richiesta\nmateriale (pag. 2)"
        elif "IL TUO PASSO" in u:
            title = re.search(r"IL TUO PASSO \(\d+ di \d+\): (.+)", u).group(1)
            t = f"## {title}\n\nTesto della sezione {title}."
        else:
            t = "risposta finale"
        h.send("delta", rid=rid, content=t, thinking="")
        return t, [], {}

    def once(self, h, model, messages, st, schema=None, on_text=None):
        u = messages[-1]["content"]
        s = json.dumps(schema or {})
        self.calls.append(("once", s, u))
        if "impegnativo" in s:
            return json.dumps({"impegnativo": self.impegnativo})
        if "ricerche" in s:
            return json.dumps({"ricerche": self.ricerche})
        if '"nomi"' in s:
            return json.dumps({"nomi": self.nomi})
        if "coerente" in s:
            return json.dumps(self.premesse)
        if "categorie" in s:
            return json.dumps({"categorie": [{"nome": "Quantizzazione", "descrizione": "pochi bit"}],
                               "documenti": [{"n": 1, "citazione": "a", "metodo": "m | x", "dati": "C4", "risultato": "ok",
                                              "categorie": ["Quantizzazione"]},
                                             {"n": 2, "citazione": "b", "metodo": "m2", "dati": "Pile", "risultato": "ok",
                                              "categorie": ["Quantizzazione"]}],
                               "risultati": [{"testo": "4 bit quasi senza perdita", "categoria": "Quantizzazione",
                                              "documenti": [1, 2], "relazione": "condiviso", "pagine": "1:3, 2:5"},
                                             {"testo": "fuori indice", "categoria": "Altro", "documenti": [9],
                                              "relazione": "unico", "pagine": ""}]})
        if "problemi" in s:
            return json.dumps(self.review)
        if '"tipo"' in s:
            return json.dumps(self.plan_json)
        if "Riscrivi la sezione" in u:
            sec = u.split("SEZIONE DA CORREGGERE:\n", 1)[1].split("\n\nRiscrivi la sezione")[0]
            return sec + " (corretta)"
        return "x"


def make(ctx=8192, model=None):
    h = FakeWindow()
    events = []
    h.settings = {"num_ctx": ctx, "model": "m"}
    h.streams, h.runs = {}, {}
    h.docs = C.docmod.DocStore(tempfile.mkdtemp(prefix="studiolo-test-"))
    h.send = lambda k, **p: events.append((k, p))
    m = model or FakeModel()
    h._stream_once = lambda rid, body, st: m.stream(h, rid, body, st)
    h._llm_once = lambda model_, messages, st, schema=None, on_text=None: m.once(h, model_, messages, st, schema, on_text)
    return h, events, m


def run_chat(h, events, msg, timeout=20):
    h.do_chat(msg)
    t = time.time()
    while not any(k == "done" and p.get("rid") == msg["rid"] for k, p in events):
        if time.time() - t > timeout:
            raise TimeoutError("la chat non è finita")
        time.sleep(0.02)
    return next(p for k, p in events if k == "done" and p.get("rid") == msg["rid"])


def text_of(events, rid):
    return "".join(p.get("content", "") for k, p in events if k == "delta" and p.get("rid") == rid)
