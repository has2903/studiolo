"""Traduzione di documenti interi mantenendo il formato: Word, PowerPoint, Excel, testo e Markdown; i PDF diventano
un documento Word tradotto (l'impaginazione di un PDF non si può riscrivere).

Il documento si apre e si riscrive con l'interprete di run_python (quello con python-docx, python-pptx, openpyxl):
EXTRACT dà l'elenco dei pezzi di testo, APPLY scrive la copia tradotta. In mezzo gemma traduce i pezzi a gruppi,
con risposta JSON dello stesso numero di elementi (se non torna, si traduce un pezzo alla volta).
"""
import json
import re
import subprocess
import tempfile
from pathlib import Path

import pdfutil

EXT = (".docx", ".pptx", ".xlsx", ".txt", ".md", ".pdf")
BATCH_CHARS, BATCH_ITEMS = 2500, 30

# ogni pezzo: [dove, testo]; "dove" lo capisce solo APPLY
EXTRACT = r'''
import json, sys
path, ext = sys.argv[1], sys.argv[2]
segs = []
def paras_docx(container, where):
    for i, p in enumerate(container.paragraphs):
        if p.text.strip(): segs.append([where + ["p", i], p.text])
    for t, table in enumerate(getattr(container, "tables", [])):
        for r, row in enumerate(table.rows):
            for c, cell in enumerate(row.cells):
                paras_docx(cell, where + ["t", t, r, c])
if ext == ".docx":
    import docx
    d = docx.Document(path)
    paras_docx(d, ["body"])
    for s, sec in enumerate(d.sections):
        for part in ("header", "footer"):
            paras_docx(getattr(sec, part), [part, s])
elif ext == ".pptx":
    import pptx
    pr = pptx.Presentation(path)
    for si, slide in enumerate(pr.slides):
        for hi, sh in enumerate(slide.shapes):
            if sh.has_text_frame:
                for pi, p in enumerate(sh.text_frame.paragraphs):
                    t = "".join(r.text for r in p.runs)
                    if t.strip(): segs.append([[si, hi, "f", pi], t])
            if getattr(sh, "has_table", False) and sh.has_table:
                for r, row in enumerate(sh.table.rows):
                    for c, cell in enumerate(row.cells):
                        for pi, p in enumerate(cell.text_frame.paragraphs):
                            t = "".join(x.text for x in p.runs)
                            if t.strip(): segs.append([[si, hi, "t", r, c, pi], t])
elif ext == ".xlsx":
    import openpyxl
    wb = openpyxl.load_workbook(path)
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                v = cell.value
                if isinstance(v, str) and v.strip() and not v.startswith("=") and any(ch.isalpha() for ch in v):
                    segs.append([[ws.title, cell.coordinate], v])
print(json.dumps(segs))
'''

APPLY = r'''
import json, sys
path, ext, out, segs_file = sys.argv[1:5]
segs = json.load(open(segs_file, encoding="utf-8"))
def put_runs(p, text):
    runs = list(p.runs)
    if not runs:
        p.add_run(text); return
    runs[0].text = text          # il formato del primo pezzo vale per tutto il paragrafo
    for r in runs[1:]: r.text = ""
if ext == ".docx":
    import docx
    d = docx.Document(path)
    def find(where):
        kind = where[0]
        if kind == "body": cont, rest = d, where[1:]
        else: cont, rest = getattr(d.sections[where[1]], kind), where[2:]
        while rest[0] == "t":
            cont = cont.tables[rest[1]].rows[rest[2]].cells[rest[3]]; rest = rest[4:]
        return cont.paragraphs[rest[1]]
    for where, text in segs: put_runs(find(where), text)
    d.save(out)
elif ext == ".pptx":
    import pptx
    pr = pptx.Presentation(path)
    for where, text in segs:
        sh = pr.slides[where[0]].shapes[where[1]]
        if where[2] == "f": p = sh.text_frame.paragraphs[where[3]]
        else: p = sh.table.rows[where[3]].cells[where[4]].text_frame.paragraphs[where[5]]
        put_runs(p, text)
    pr.save(out)
elif ext == ".xlsx":
    import openpyxl
    wb = openpyxl.load_workbook(path)
    for (sheet, coord), text in segs: wb[sheet][coord].value = text
    wb.save(out)
else:   # da PDF: un documento Word con un paragrafo per pezzo, le pagine separate
    import docx
    d = docx.Document()
    page = None
    for (pg, _), text in segs:
        if page is not None and pg != page: d.add_page_break()
        page = pg
        d.add_paragraph(text)
    d.save(out)
'''


def _run(python, script, *args):
    r = subprocess.run([python, "-c", script, *map(str, args)], capture_output=True, text=True, timeout=600)
    if r.returncode:
        err = (r.stderr or r.stdout).strip().splitlines()
        if any("No module named" in x for x in err):
            raise ModuleNotFoundError(err[-1])
        raise RuntimeError(err[-1] if err else f"codice {r.returncode}")
    return r.stdout


def _text_segments(text):
    """Paragrafi separati da righe vuote; i blocchi di codice Markdown restano interi e non si traducono."""
    segs, code = [], False
    for i, block in enumerate(re.split(r"\n\s*\n", text)):
        fences = block.count("```")
        segs.append([i, block, code or fences > 0])
        if fences % 2:
            code = not code
    return segs


def extract(path, python):
    """Ritorna (pezzi [[dove, testo]], come rimetterli insieme)."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext in (".docx", ".pptx", ".xlsx"):
        return json.loads(_run(python, EXTRACT, path, ext)), ext
    if ext == ".pdf":
        pages = pdfutil.text(path, layout=False).split("\f")
        segs = []
        for pg, page in enumerate(pages):
            for k, para in enumerate(re.split(r"\n\s*\n", page)):
                para = re.sub(r"-\n(\w)", r"\1", para)                 # parole spezzate a fine riga
                para = " ".join(para.split())
                if para:
                    segs.append([[pg, k], para])
        return segs, ".pdf"
    text = path.read_text(encoding="utf-8", errors="replace")
    return [[i, b] for i, b, skip in _text_segments(text) if b.strip() and not skip], ext


def write(path, ext, segs, out, python):
    path, out = Path(path), Path(out)
    if ext in (".docx", ".pptx", ".xlsx", ".pdf"):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(segs, f)
        try:
            _run(python, APPLY, path, ext, out, f.name)
        finally:
            Path(f.name).unlink(missing_ok=True)
        return
    blocks = _text_segments(path.read_text(encoding="utf-8", errors="replace"))
    new = dict((i, t) for i, t in segs)
    out.write_text("\n\n".join(new.get(i, b) for i, b, _ in blocks), encoding="utf-8")


def batches(segs):
    cur, size = [], 0
    for s in segs:
        if cur and (size + len(s[1]) > BATCH_CHARS or len(cur) >= BATCH_ITEMS):
            yield cur
            cur, size = [], 0
        cur.append(s)
        size += len(s[1])
    if cur:
        yield cur


PROMPT = """Sei un traduttore professionista. Traduci in {lang} ognuno dei testi numerati qui sotto, che sono pezzi
dello stesso documento (titoli, paragrafi, celle). Regole: traduzione fedele e naturale, stesso tono; numeri, unità,
formule, nomi propri, sigle, codice, link e segnaposto restano come sono; non aggiungere spiegazioni né note; se un
pezzo è già in {lang} o non va tradotto, ricopialo uguale. Rispondi SOLO con il JSON {{"t": [...]}}, con esattamente
{n} stringhe, nello stesso ordine.

{items}"""
SCHEMA = {"type": "object", "properties": {"t": {"type": "array", "items": {"type": "string"}}}, "required": ["t"]}


def translate_segments(segs, lang, ask, on_progress=lambda done, total: None, should_stop=lambda: False):
    """ask(prompt, schema) -> testo JSON. Ritorna i pezzi tradotti, nello stesso ordine."""
    out, total, done = [], sum(len(s[1]) for s in segs), 0
    for group in batches(segs):
        if should_stop():
            raise RuntimeError("annullato")
        items = "\n\n".join(f"[{k + 1}] {s[1]}" for k, s in enumerate(group))
        tr = None
        try:
            tr = json.loads(ask(PROMPT.format(lang=lang, n=len(group), items=items), SCHEMA)).get("t")
        except (ValueError, AttributeError):
            pass
        if not isinstance(tr, list) or len(tr) != len(group):
            tr = []                    # il gruppo non torna: un pezzo alla volta
            for s in group:
                try:
                    one = json.loads(ask(PROMPT.format(lang=lang, n=1, items="[1] " + s[1]), SCHEMA)).get("t") or [s[1]]
                except (ValueError, AttributeError):
                    one = [s[1]]
                tr.append(one[0])
        out += [[s[0], str(t)] for s, t in zip(group, tr)]
        done += sum(len(s[1]) for s in group)
        on_progress(done, total)
    return out


def out_name(path, lang_code):
    p = Path(path)
    ext = ".docx" if p.suffix.lower() == ".pdf" else p.suffix
    return f"{p.stem} ({lang_code}){ext}"
