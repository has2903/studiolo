"""Ricerca negli appunti: per parole (BM25) e per significato (embedding), tutto locale.

Il testo dei file viene diviso in pezzi (~1200 caratteri); la ricerca restituisce i pezzi più
pertinenti con il nome del file e, per i PDF, la pagina. L'indice è salvato in data/notes_index.json
e aggiornato solo per i file cambiati.

Per significato: ogni pezzo viene trasformato in un vettore da un modello di embedding di Ollama
(embeddinggemma, ~600 MB) e salvato in data/notes_vectors.bin. Una domanda trova così anche i brani
che dicono la stessa cosa con parole diverse (o in un'altra lingua). Le due classifiche vengono unite
(reciprocal rank fusion). Senza il modello resta la sola ricerca per parole.
"""
import array
import hashlib
import json
import math
import re
import subprocess
import threading
import time
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path

TEXT_EXT = {".md", ".txt", ".tex", ".rst", ".py", ".m", ".c", ".cpp", ".h", ".hpp", ".java",
            ".js", ".ts", ".json", ".yaml", ".yml", ".csv", ".org", ".ipynb", ".html"}
DOC_EXT = {".pdf", ".docx", ".odt", ".pptx"}
SKIP_DIRS = {"node_modules", "__pycache__", "vendor", "venv", ".venv", "build", "dist", "site-packages",
             "data", "target", ".git"}
MAX_FILES = 6000
MAX_TEXT_SIZE = 3_000_000
CHUNK = 1200
OVERLAP = 200

STOP = set("""il lo la i gli le un uno una di a da in con su per tra fra e o ma se che chi non come più
del dello della dei degli delle al allo alla ai agli alle dal dallo dalla dai dagli dalle nel nello
nella nei negli nelle sul sullo sulla sui sugli sulle è sono essere ha hanno questo questa questi
queste quello quella ci si mi ti vi ne anche quindi poi dove quando cosa
the a an of to in on for and or is are be with as by at from this that these those it its not
""".split())


def normalize(text):
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def tokens(text):
    # parole ridotte a 7 caratteri: stemming grezzo che unisce matrice/matrici, rotazione/rotazioni
    return [w[:7] for w in re.findall(r"[a-z0-9]{2,}", normalize(text)) if w not in STOP]


def extract_text(path: Path):
    ext = path.suffix.lower()
    try:
        if ext == ".pdf":
            r = subprocess.run(["pdftotext", "-enc", "UTF-8", str(path), "-"], capture_output=True,
                               text=True, timeout=60)
            return r.stdout
        if ext in (".docx", ".odt", ".pptx"):
            with zipfile.ZipFile(path) as z:
                names = {".docx": ["word/document.xml"], ".odt": ["content.xml"]}.get(ext) or \
                    sorted(n for n in z.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml"))
                xml = " ".join(z.read(n).decode("utf-8", "replace") for n in names if n in z.namelist())
            xml = re.sub(r"</(w:p|text:p|a:p)>", "\n", xml)
            return re.sub(r"<[^>]+>", "", xml)
        if ext == ".ipynb":
            nb = json.loads(path.read_text(errors="replace"))
            return "\n\n".join("".join(c.get("source", "")) for c in nb.get("cells", []))
        return path.read_text(errors="replace")
    except Exception:
        return ""


def chunks(text):
    return [c for c, _ in chunks_pos(text)]


def chunks_pos(text):
    """Pezzi con la loro posizione nel testo (serve a sapere la pagina dei PDF, separata da \\f)."""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    out, i = [], 0
    while i < len(text):
        end = min(len(text), i + CHUNK)
        if end < len(text):  # taglia a fine paragrafo/frase se possibile
            cut = max(text.rfind("\n\n", i + CHUNK // 2, end), text.rfind(". ", i + CHUNK // 2, end))
            if cut > 0:
                end = cut + 1
        out.append((text[i:end].strip(), i))
        if end >= len(text):
            break
        i = max(end - OVERLAP, i + 1)
    return [(c, pos) for c, pos in out if len(c) > 40]


def _key(text):
    return hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()[:20]


class NotesIndex:
    def __init__(self, index_file: Path, embed=None):
        """embed(lista di testi, è_domanda) -> lista di vettori normalizzati, oppure solleva un'eccezione."""
        self.index_file = index_file
        self.vec_file = index_file.with_name("notes_vectors.bin")
        self.embed = embed
        self.vecs = {}    # chiave del pezzo -> array('f')
        self.dim = 0
        self.files = {}   # path -> {"mtime", "chunks": [text], "toks": [[token]]}
        self.lock = threading.Lock()
        self.building = False
        self.status = "non indicizzato"
        self._stats = None
        try:
            self.files = json.loads(index_file.read_text()).get("files", {})
            self.status = self._summary()
        except (OSError, ValueError):
            pass
        self._load_vecs()

    def _load_vecs(self):
        try:
            raw = self.vec_file.read_bytes()
            dim = int.from_bytes(raw[:4], "little")
            rec = 20 + dim * 4
            for o in range(4, len(raw) - rec + 1, rec):
                a = array.array("f")
                a.frombytes(raw[o + 20:o + rec])
                self.vecs[raw[o:o + 20].decode()] = a
            self.dim = dim
        except (OSError, ValueError):
            self.vecs = {}

    def _save_vecs(self, keep):
        if not self.dim:
            return
        out = bytearray(self.dim.to_bytes(4, "little"))
        for k in keep:
            v = self.vecs.get(k)
            if v is not None and len(v) == self.dim:
                out += k.encode() + v.tobytes()
        tmp = self.vec_file.with_suffix(".tmp")
        tmp.write_bytes(bytes(out))
        tmp.replace(self.vec_file)

    def semantic_ready(self):
        keys = [_key(c) for f in self.files.values() for c in f["chunks"]]
        return bool(keys) and all(k in self.vecs for k in keys)

    def embed_missing(self, progress=None):
        """Calcola i vettori dei pezzi che non li hanno ancora (solo quelli nuovi o cambiati)."""
        if not self.embed:
            return "ricerca per significato non disponibile"
        todo = []
        for f in self.files.values():
            for c in f["chunks"]:
                k = _key(c)
                if k not in self.vecs:
                    todo.append((k, c))
        done = 0
        for i in range(0, len(todo), 24):
            batch = todo[i:i + 24]
            vs = self.embed([c for _, c in batch], False)
            for (k, _), v in zip(batch, vs):
                self.vecs[k] = array.array("f", v)
                self.dim = len(v)
            done += len(batch)
            if progress:
                progress(f"significato {done}/{len(todo)}…")
        keys = [_key(c) for f in self.files.values() for c in f["chunks"]]
        self._save_vecs(keys)
        return None

    def _summary(self):
        n = sum(len(f["chunks"]) for f in self.files.values())
        return f"{len(self.files)} file, {n} brani"

    def scan(self, folders):
        found = []
        for folder in folders:
            root = Path(folder).expanduser()
            if not root.is_dir():
                continue
            for p in root.rglob("*"):
                if len(found) >= MAX_FILES:
                    return found
                if any(part.startswith(".") or part in SKIP_DIRS for part in p.relative_to(root).parts[:-1]):
                    continue
                if p.name.startswith(".") or not p.is_file():
                    continue
                ext = p.suffix.lower()
                if ext in TEXT_EXT or ext in DOC_EXT:
                    try:
                        if p.stat().st_size <= (60_000_000 if ext in DOC_EXT else MAX_TEXT_SIZE):
                            found.append(p)
                    except OSError:
                        pass
        return found

    def build(self, folders, progress=None):
        if self.building:
            return
        self.building = True
        try:
            paths = self.scan(folders)
            keep = {}
            for n, p in enumerate(paths):
                key = str(p)
                mtime = p.stat().st_mtime
                old = self.files.get(key)
                # i PDF indicizzati prima delle pagine vengono rifatti una volta
                if old and old["mtime"] == mtime and (p.suffix.lower() != ".pdf" or "pages" in old):
                    keep[key] = old
                else:
                    text = extract_text(p)
                    cp = chunks_pos(text)
                    cs = [c for c, _ in cp]
                    keep[key] = {"mtime": mtime, "chunks": cs, "toks": [tokens(c) for c in cs]}
                    if "\f" in text:  # PDF: pagina di ogni pezzo
                        keep[key]["pages"] = [text.count("\f", 0, pos) + 1 for _, pos in cp]
                if progress and n % 25 == 0:
                    progress(f"indicizzo {n + 1}/{len(paths)}…")
            with self.lock:
                self.files = {k: v for k, v in keep.items() if v["chunks"]}
                self._stats = None
            self.index_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.index_file.with_suffix(".tmp")
            tmp.write_text(json.dumps({"built": time.time(), "files": self.files}))
            tmp.replace(self.index_file)
            self.status = self._summary()
            if self.embed:
                try:
                    err = self.embed_missing(progress)
                except Exception as e:
                    err = f"significato non disponibile ({e})"
                self.status = self._summary() + (" · per parole e per significato" if not err and self.semantic_ready() else f" · solo per parole: {err}" if err else "")
        finally:
            self.building = False

    def _prepare(self):
        if self._stats is None:
            docs, df = [], Counter()
            for path, f in self.files.items():
                for i, t in enumerate(f["toks"]):
                    tf = Counter(t)
                    docs.append((path, i, tf, len(t)))
                    df.update(tf.keys())
            avg = sum(d[3] for d in docs) / max(1, len(docs))
            self._stats = (docs, df, avg)
        return self._stats

    def search(self, query, k=5, folder_names=False):
        """Ricerca ibrida: per parole e, se ci sono i vettori, per significato; classifiche unite con RRF."""
        words = self._search_bm25(query, k=40)
        sem = []
        if self.embed and self.vecs:
            try:
                sem = self._search_vec(query, k=40)
            except Exception:
                sem = []
        if not sem:
            return self._finish(words, k)
        rrf = Counter()
        for rank, (_, path, i) in enumerate(words):
            rrf[(path, i)] += 1 / (60 + rank)
        for rank, (_, path, i) in enumerate(sem):
            rrf[(path, i)] += 1 / (60 + rank)
        merged = sorted(((v, p, i) for (p, i), v in rrf.items()), reverse=True)
        return self._finish(merged, k)

    def _search_vec(self, query, k):
        q = self.embed([query], True)[0]
        scored = []
        with self.lock:
            for path, f in self.files.items():
                for i, c in enumerate(f["chunks"]):
                    v = self.vecs.get(_key(c))
                    if v is not None and len(v) == len(q):
                        s = sum(a * b for a, b in zip(q, v))
                        if s > 0.35:
                            scored.append((s, path, i))
        scored.sort(reverse=True)
        return scored[:k]

    def _finish(self, scored, k):
        out, per_file = [], Counter()
        with self.lock:
            for s, path, i in scored:
                if per_file[path] >= 2:   # non più di 2 brani dallo stesso file
                    continue
                f = self.files.get(path)
                if not f or i >= len(f["chunks"]):
                    continue
                per_file[path] += 1
                r = {"path": path, "score": round(s, 3), "text": f["chunks"][i]}
                if f.get("pages"):
                    r["page"] = f["pages"][i]
                out.append(r)
                if len(out) >= k:
                    break
        return out

    def _search_bm25(self, query, k=40):
        with self.lock:
            docs, df, avg = self._prepare()
            q = set(tokens(query))
            if not q or not docs:
                return []
            N = len(docs)
            k1, b = 1.4, 0.75
            scored = []
            for path, i, tf, length in docs:
                s = 0.0
                for t in q:
                    if t in tf:
                        idf = math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5))
                        s += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * length / avg))
                # bonus se la parola cercata è nel nome del file
                name = normalize(Path(path).stem)
                s += sum(0.8 for t in q if t in name)
                if s > 0:
                    scored.append((s, path, i))
            scored.sort(reverse=True)
            return scored[:k]
