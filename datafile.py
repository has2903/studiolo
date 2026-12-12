"""File di dati allegati alla chat (CSV, TSV, Excel, ODS, JSON): si salvano in DATA/files e si descrivono a gemma
con un'anteprima dei dati grezzi; l'analisi vera la fa gemma con run_python (pandas) leggendo il file dal percorso.

L'anteprima la calcola l'interprete di run_python (quello con pandas), così vede i dati come li vedrà gemma.
"""
import json
import re
import time
import subprocess
import uuid
from pathlib import Path

EXT = (".csv", ".tsv", ".xlsx", ".xlsm", ".xls", ".ods", ".json")

_SCRIPT = r'''
import json, sys
path, ext = sys.argv[1], sys.argv[2]
out = {}
try:
    import pandas as pd
except ImportError:
    pd = None
def cell(v):
    if v is None: return ""
    try:
        if v != v: return ""          # NaN
    except Exception: pass
    s = str(v).replace("|", "\\|").replace("\n", " ")
    return s if len(s) <= 40 else s[:39] + "…"
if pd is None:
    if ext not in (".csv", ".tsv"):
        print(json.dumps({"error": "pandas"})); sys.exit()
    import csv
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        sample = f.read(20000); f.seek(0)
        dialect = csv.Sniffer().sniff(sample) if ext == ".csv" else csv.excel_tab
        rows = list(csv.reader(f, dialect))
    head, body = (rows[0], rows[1:]) if rows else ([], [])
    out = {"rows": len(body), "columns": [{"name": h, "type": "?"} for h in head],
           "head": [[cell(v) for v in r] for r in body[:10]], "sheets": []}
else:
    sheets = []
    if ext in (".csv", ".tsv"):
        df = pd.read_csv(path, sep=None if ext == ".csv" else "\t", engine="python", encoding_errors="replace")
    elif ext == ".json":
        df = pd.read_json(path)
    else:
        book = pd.read_excel(path, sheet_name=None)
        sheets = list(book)
        df = book[sheets[0]] if sheets else pd.DataFrame()
    out = {"rows": int(df.shape[0]), "columns": [{"name": str(c), "type": str(t)} for c, t in df.dtypes.items()],
           "head": [[cell(v) for v in r] for r in df.head(10).itertuples(index=False)], "sheets": sheets,
           "missing": {str(c): int(n) for c, n in df.isna().sum().items() if n}}
print(json.dumps(out))
'''


def store(folder, name, raw):
    """Salva il file allegato in una cartella tutta sua e ne ritorna il percorso."""
    safe = re.sub(r"[^\w.\- ]+", "_", Path(name).name) or "dati.csv"
    # una cartella per allegato (due file con lo stesso nome non si sovrascrivono), con un nome leggibile:
    # «2026-12-12 relazione.pdf», poi «2026-12-12 relazione.pdf (2)»…
    base = f"{time.strftime('%Y-%m-%d')} {safe}"[:90].rstrip(" .")
    d = Path(folder) / base
    k = 2
    while d.exists():
        d = Path(folder) / f"{base} ({k})"
        k += 1
    d.mkdir(parents=True)
    p = d / safe
    p.write_bytes(raw)
    return p


def preview(path, python):
    """Righe, colonne con tipo, prime 10 righe grezze, fogli; {"error": "pandas"} se servono le librerie."""
    path = Path(path)
    try:
        r = subprocess.run([python, "-c", _SCRIPT, str(path), path.suffix.lower()], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"error": str(e)}
    if r.returncode:
        err = (r.stderr or r.stdout).strip().splitlines()
        return {"error": err[-1] if err else f"codice {r.returncode}"}
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"error": "anteprima non leggibile"}


def describe(name, path, info):
    """Il testo che accompagna il file nel messaggio a gemma: dove sta, com'è fatto, le prime righe grezze."""
    cols = info.get("columns", [])
    lines = [f"**Dati: {name}** — file `{path}` ({info.get('rows', '?')} righe × {len(cols)} colonne"
             + (f"; fogli: {', '.join(info['sheets'])}, mostrato il primo" if len(info.get("sheets") or []) > 1 else "") + ")"]
    if cols:
        lines.append("Colonne: " + ", ".join(f"{c['name']} ({c['type']})" for c in cols))
    if info.get("missing"):
        lines.append("Valori mancanti: " + ", ".join(f"{k}: {v}" for k, v in info["missing"].items()))
    if cols and info.get("head"):
        lines.append("Prime righe (dati grezzi):\n")
        lines.append("| " + " | ".join(c["name"].replace("|", "\\|") for c in cols) + " |")
        lines.append("|" + "---|" * len(cols))
        lines += ["| " + " | ".join(r) + " |" for r in info["head"]]
    return "\n".join(lines)


# ---------- documenti Word e PowerPoint allegati: testo per gemma, file su disco per modificarli con Python ----------
DOC_EXT = (".docx", ".pptx")

_DOC_SCRIPT = r'''
import json, sys
path = sys.argv[1]
out = []
try:
    if path.lower().endswith(".docx"):
        import docx
        d = docx.Document(path)
        for p in d.paragraphs:
            if p.text.strip():
                st = p.style.name if p.style is not None else ""
                out.append(("#" * int(st.split()[-1]) + " " if st.startswith("Heading") and st.split()[-1].isdigit() else "") + p.text)
        for i, t in enumerate(d.tables, 1):
            out.append(f"\n[Tabella {i}]")
            for r in t.rows[:30]:
                out.append(" | ".join(c.text.strip() for c in r.cells))
    else:
        import pptx
        pr = pptx.Presentation(path)
        for i, s in enumerate(pr.slides, 1):
            out.append(f"\n[Diapositiva {i}]")
            for sh in s.shapes:
                if sh.has_text_frame and sh.text_frame.text.strip():
                    out.append(sh.text_frame.text)
    print(json.dumps({"text": "\n".join(out)}))
except ImportError:
    print(json.dumps({"error": "pandas"}))
'''


def doc_text(path, python, limit=30000):
    try:
        r = subprocess.run([python, "-c", _DOC_SCRIPT, str(path)], capture_output=True, text=True, timeout=120)
        info = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {"error": (r.stderr.strip().splitlines() or ["?"])[-1]}
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        return {"error": str(e)}
    if "text" in info and len(info["text"]) > limit:
        info["text"] = info["text"][:limit] + "\n[…il resto del documento è nel file]"
    return info


def describe_doc(name, path, text):
    kind = "Word" if str(path).lower().endswith(".docx") else "PowerPoint"
    return (f"**Documento {kind}: {name}** — file `{path}` (per modificarlo aprilo con run_python da questo percorso e "
            f"salva la versione nuova nella cartella corrente)\n\nContenuto:\n\n{text}")
