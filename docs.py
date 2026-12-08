"""📄 Documenti grandi: testo diviso per pagine, salvato in data/docs, letto a parti e ritrovato per pagina.

Un documento troppo grande per la memoria del modello non va nel messaggio: si salva qui (id = hash del testo)
con le sue pagine, una "mappa" (riassunto di ogni parte, scritto durante la prima lettura) e si consulta con
search() e page_text()."""
import hashlib
import json
import re
import time
import unicodedata
from pathlib import Path

CHARS_PER_TOKEN = 3.5


def tokens(text):
    return int(len(text) / CHARS_PER_TOKEN)


class DocStore:
    def __init__(self, folder):
        self.dir = Path(folder)

    def _file(self, doc_id):
        if not re.fullmatch(r"[0-9a-f]{8,40}", str(doc_id or "")):
            raise ValueError("id documento non valido")
        return self.dir / f"{doc_id}.json"

    def store(self, name, pages):
        pages = [p.strip("\n") for p in pages]
        while pages and not pages[-1].strip():
            pages.pop()
        doc_id = hashlib.sha1("\f".join(pages).encode()).hexdigest()[:16]
        f = self._file(doc_id)
        if f.exists():
            d = json.loads(f.read_text())
            if d.get("name") != name:
                d["name"] = name
                f.write_text(json.dumps(d, ensure_ascii=False))
        else:
            self.dir.mkdir(parents=True, exist_ok=True)
            d = {"id": doc_id, "name": name, "pages": pages, "map": [], "created": time.time()}
            f.write_text(json.dumps(d, ensure_ascii=False))
        return {"id": doc_id, "name": name, "pages": len(pages), "tokens": tokens("".join(pages))}

    def load(self, doc_id):
        try:
            return json.loads(self._file(doc_id).read_text())
        except (OSError, ValueError):
            return None

    def save(self, doc_id, **fields):
        """Aggiorna campi del documento (map = riassunti delle parti, card = scheda)."""
        d = self.load(doc_id)
        if d:
            d.update(fields)
            self._file(doc_id).write_text(json.dumps(d, ensure_ascii=False))


def split_text_pages(text, size=3500):
    """Testo senza pagine (es. .txt): "pagine" da ~size caratteri, tagliate tra un paragrafo e l'altro."""
    pages, cur = [], ""
    for para in re.split(r"(\n\s*\n)", text):
        if len(cur) + len(para) > size and cur.strip():
            pages.append(cur)
            cur = ""
        while len(para) > size * 1.5:
            cut = para.rfind("\n", 0, size) if para.rfind("\n", 0, size) > size // 2 else size
            pages.append(para[:cut])
            para = para[cut:]
        cur += para
    if cur.strip():
        pages.append(cur)
    return pages or [text]


def chunks(pages, budget_chars):
    """Parti consecutive di pagine, ognuna entro budget_chars. Ritorna [(prima, ultima)] numerate da 1."""
    out, start, size = [], 1, 0
    for n, p in enumerate(pages, 1):
        if size and size + len(p) > budget_chars:
            out.append((start, n - 1))
            start, size = n, 0
        size += len(p) + 12
    if pages:
        out.append((start, len(pages)))
    # l'ultima parte troppo piccola si unisce alla precedente se ci sta
    if len(out) > 1:
        a, b = out[-1]
        if sum(len(p) for p in pages[a - 1:b]) < budget_chars * 0.25:
            pa, _ = out[-2]
            if sum(len(p) for p in pages[pa - 1:b]) <= budget_chars * 1.15:
                out[-2:] = [(pa, b)]
    return out


def page_text(doc, first, last, limit=None):
    """Testo delle pagine first..last con il segno [pag. N]; se supera limit si ferma prima (e lo dice)."""
    pages = doc["pages"]
    first, last = max(1, first), min(len(pages), last)
    out, size = [], 0
    for n in range(first, last + 1):
        block = f"[pag. {n}]\n{pages[n - 1].strip()}"
        if limit and size + len(block) > limit and out:
            out.append(f"[…fermato alla pagina {n - 1} per spazio: chiedi le pagine {n}-{last} a parte]")
            break
        out.append(block)
        size += len(block)
    return "\n\n".join(out)


def parse_pages(spec, total):
    """'12', '12-15', '3,7-9' → lista di intervalli (a, b)."""
    out = []
    for part in re.split(r"[,;\s]+", str(spec or "").strip()):
        m = re.fullmatch(r"(\d+)(?:\s*[-–]\s*(\d+))?", part)
        if m:
            a = int(m.group(1))
            b = int(m.group(2) or a)
            if a > b:
                a, b = b, a
            a = max(1, a)
            if a <= min(total, b):
                out.append((a, min(total, b)))
    return out


def _norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


STOP = set("che con per una uno del della delle dei degli dal dalla nel nella nei sul sulla gli le la il lo un di da in su tra fra non come cosa sono essere anche piu questo questa quello quella quali quale dove quando the and for with from that this are was".split())


def search(doc, query, k=6, width=500):
    """Pagine più pertinenti per le parole della ricerca (frequenza, con peso alle parole rare)."""
    terms = [t for t in re.findall(r"\w+", _norm(query)) if len(t) >= 3 and t not in STOP]
    if not terms:
        return []
    pages = [_norm(p) for p in doc["pages"]]
    df = {t: sum(1 for p in pages if t in p) or 1 for t in terms}
    scored = []
    for n, p in enumerate(pages, 1):
        score, hits = 0.0, 0
        for t in terms:
            c = p.count(t)
            if c:
                hits += 1
                score += (1 + min(c, 10) ** 0.5) * (len(pages) / df[t]) ** 0.5
        if score:
            score *= hits / len(terms)       # premiare le pagine con più parole diverse della ricerca
            scored.append((score, n))
    scored.sort(reverse=True)
    out = []
    for score, n in scored[:k]:
        raw, low = doc["pages"][n - 1], pages[n - 1]
        pos = min((low.find(t) for t in terms if t in low), default=0)
        a = max(0, pos - width * 2 // 5)
        out.append({"page": n, "score": round(score, 3), "snippet": re.sub(r"\s+", " ", raw[a:a + width]).strip()})
    return out


NAME_RE = re.compile(r"\b(?:[A-Z][a-z]+[A-Z][\w-]*|[A-Z]{2,}[\w-]*|[A-Z][a-z]{2,}\d*)\b")


def names(doc, k=40):
    """Nomi propri e sigle più frequenti del documento (Akida, Loihi, DAVIS, EuroSAT...), esclusi le parole comuni
    scritte con la maiuscola a inizio frase."""
    text = "\n".join(doc["pages"])
    counts = {}
    for m in NAME_RE.finditer(text):
        counts[m.group(0)] = counts.get(m.group(0), 0) + 1
    low = {}
    for w in re.findall(r"\b[a-z][\w-]*\b", text):
        low[w] = low.get(w, 0) + 1
    out = [(c, w) for w, c in counts.items()
           if c >= 2 and len(w) >= 3 and low.get(w.lower(), 0) <= c * 0.3 and w.lower() not in STOP]
    out.sort(reverse=True)
    return [w for _, w in out[:k]]


def shared_names(docs, k=300):
    """Nomi propri e sigle che compaiono in più documenti: {nome: [nomi dei documenti]}. Un nome come DAVIS346
    conta anche come DAVIS, così le varianti di un modello si ritrovano."""
    def stem(w):
        return re.sub(r"[\d-]+$", "", w) if re.search(r"[A-Za-z]{3}[\d-]+$", w) else w
    counts = []
    for d in docs:
        c = {}
        for w in re.findall(r"[\w-]+", "\n".join(d["pages"])):
            for x in {w, stem(w)}:
                c[x] = c.get(x, 0) + 1
        counts.append(c)
    cand = []
    for d in docs:
        cand += [stem(w) for w in names(d, k)]
    scored = []
    for w in dict.fromkeys(cand):
        if w in GENERIC:
            continue
        hits = [(d["name"], c[w]) for d, c in zip(docs, counts) if w in c]
        caps = sum(n for _, n in hits)
        lower = sum(c.get(w.lower(), 0) for c in counts) if w.lower() != w else 0
        if len(hits) > 1 and lower <= caps * 0.2:       # parola comune scritta maiuscola: no
            # prima i nomi presenti in più documenti e citati più volte in ognuno (non solo in bibliografia)
            scored.append((len(hits), min(n for _, n in hits), w, [nm for nm, _ in hits]))
    scored.sort(key=lambda x: (-x[0], -x[1]))
    return {w: where for _, _, w, where in scored}


GENERIC = set("""IEEE Figure Fig Table Conference Proceedings International Journal Transactions Science Sciences University
However Moreover Nevertheless Additionally Finally Page Sect Sec Section Lecture Notes Systems Pattern Intelligence Artificial
Circuits Society Research Learning Neural Networks Deep Processing Computer Vision Engineering Institute Department Abstract
Introduction Conclusion Conclusions References Appendix Chapter Results Methods Discussion Furthermore Therefore Thus Then Since
Jan Feb Mar Apr May Jun Jul Aug Sep Sept Oct Nov Dec January February March April June July August September October November
December Eq Equation Ref Refs Vol Pages Figures Tables""".split())
