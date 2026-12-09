"""Riordinare una cartella di articoli scientifici (PDF): di ognuno titolo, autori, anno, DOI o arXiv e doppioni.
Serve agli strumenti dell'agente scan_papers e move_files: gemma propone i nomi nuovi, una bibliografia BibTeX e
dove mettere i doppioni; l'utente approva lo spostamento, che si può annullare."""
import hashlib
import re
import unicodedata
from pathlib import Path

import pdfutil

MAX_PAPERS = 300
DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+[^\s\"<>.,;)\]])", re.I)
ARXIV_RE = re.compile(r"arXiv:\s*(\d{4}\.\d{4,5})(v\d+)?", re.I)
YEAR_RE = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")


def _norm(title):
    t = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _sha1(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _guess_title(first_page):
    """Il titolo è di solito la prima riga lunga e non banale della prima pagina."""
    for line in first_page.splitlines()[:25]:
        s = " ".join(line.split())
        if 15 <= len(s) <= 220 and not re.search(r"arxiv|doi|journal|vol\.|volume|issn|http|©|preprint|received|accepted|proceedings|conference|symposium|"
                                   r"workshop|transactions|letters|universit|politecnico|institute|department|copyright", s, re.I):
            return s
    return ""


def scan(folder, root=None):
    """Ritorna (elenco, gruppi di doppioni). Ogni voce: path, size, pages, title, title_from, year, doi, arxiv, start."""
    folder = Path(folder)
    pdfs = sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf")[:MAX_PAPERS]
    out = []
    for p in pdfs:
        e = {"path": p.relative_to(root or folder).as_posix(), "size": p.stat().st_size, "sha1": _sha1(p)}
        try:
            e["pages"], meta_title = pdfutil.info(p)
            first = pdfutil.text(p, 1, 2, layout=False)
        except pdfutil.PdfError as err:
            e["error"] = err.kind
            out.append(e)
            continue
        page1 = first.split("\f")[0]
        guess = _guess_title(page1)
        # il titolo nei metadati è spesso vuoto o un nome di file ("Microsoft Word - bozza3.docx")
        good_meta = meta_title and len(meta_title) > 10 and not re.search(r"\.(docx?|tex|dvi|pdf)$|untitled|microsoft word", meta_title, re.I)
        e["title"], e["title_from"] = (meta_title, "metadati") if good_meta else (guess, "prima pagina")
        doi = DOI_RE.search(first)
        arx = ARXIV_RE.search(first)
        years = YEAR_RE.findall(page1[:3000])
        e["doi"] = doi.group(1) if doi else ""
        e["arxiv"] = arx.group(1) if arx else ""
        e["year"] = (("20" + e["arxiv"][:2]) if e["arxiv"] else max(years) if years else "")
        e["start"] = " ".join(page1.split())[:500]
        out.append(e)
    dups, seen = [], {}
    for e in out:
        for key in ("sha1:" + e["sha1"], "doi:" + e.get("doi", "").lower(), "titolo:" + _norm(e.get("title"))):
            if key.split(":", 1)[1] and len(key) > 12:
                seen.setdefault(key, []).append(e["path"])
    groups = []
    for key, paths in seen.items():
        if len(paths) > 1 and set(paths) not in [set(g["files"]) for g in groups]:
            groups.append({"why": {"sha1": "file identici", "doi": "stesso DOI", "titolo": "stesso titolo"}[key.split(":")[0]],
                           "files": paths})
    dups = groups
    return out, dups


def merge_groups(dups):
    """Gruppi che si toccano diventano uno solo (es. file identici dentro lo stesso DOI)."""
    groups = []
    for g in dups:
        files, whys = set(g["files"]), [g["why"]]
        for h in [h for h in groups if h["files"] & files]:
            files |= h["files"]
            whys += h["whys"]
            groups.remove(h)
        groups.append({"files": files, "whys": whys})
    return [{"why": " e ".join(dict.fromkeys(g["whys"])), "files": sorted(g["files"])} for g in groups]


def _keep_rank(e, path):
    """Quale esemplare tenere: quello con il titolo nei metadati, poi senza «copia» o «(2)» nel nome, poi il più corto."""
    name = Path(path).name.lower()
    return (e.get("title_from") != "metadati", bool(re.search(r"copia|copy|\(\d+\)|_\d+\.pdf$", name)), len(name))


def report(entries, dups):
    """Testo per gemma: una scheda per articolo e i doppioni."""
    lines = [f"{len(entries)} PDF" + (f" (mostrati i primi {MAX_PAPERS})" if len(entries) >= MAX_PAPERS else "")]
    for i, e in enumerate(entries, 1):
        if e.get("error"):
            lines.append(f"\n[{i}] {e['path']} — non leggibile ({e['error']})")
            continue
        lines.append(f"\n[{i}] {e['path']}  ({e['pages']} pag., {e['size'] // 1024} KB)")
        lines.append(f"    titolo ({e['title_from']}): {e['title'] or '?'}")
        lines.append(f"    anno: {e['year'] or '?'}   DOI: {e['doi'] or '-'}   arXiv: {e['arxiv'] or '-'}")
        lines.append(f"    inizio della prima pagina: {e['start']}")
    if dups:
        lines.append("\nDOPPIONI (per ogni gruppo: un esemplare si tiene e si rinomina, gli altri vanno in Doppioni/):")
        info = {e["path"]: e for e in entries}
        for g in merge_groups(dups):
            keep = min(g["files"], key=lambda p: _keep_rank(info.get(p, {}), p))
            others = [p for p in g["files"] if p != keep]
            lines.append(f"- {g['why']}: TIENI {keep}; in Doppioni/: " + ", ".join(others))
    else:
        lines.append("\nNessun doppione trovato.")
    return "\n".join(lines)


def plan_moves(root, moves):
    """Controlla gli spostamenti [(da, a)] prima di chiedere conferma: tutto dentro la cartella, sorgenti esistenti,
    destinazioni libere e diverse tra loro. Ritorna [(Path da, Path a)]."""
    from agent_tools import AgentError, resolve
    out, targets, sources = [], set(), set()
    for src, dst in moves:
        a, b = resolve(root, src), resolve(root, dst)
        if a in sources:
            raise AgentError(f"'{src}' compare due volte: ogni file si sposta una volta sola (dei doppioni tieni un "
                             "esemplare, rinominato, e sposta solo gli altri in Doppioni/).")
        sources.add(a)
        if not a.exists():
            raise AgentError(f"'{src}' non esiste.")
        if a == b:
            continue
        if b.exists() or b in targets:
            raise AgentError(f"'{dst}' esiste già: scegli un altro nome.")
        targets.add(b)
        out.append((a, b))
    if not out:
        raise AgentError("nessuno spostamento da fare.")
    return out


def apply_moves(pairs):
    done = []
    try:
        for a, b in pairs:
            b.parent.mkdir(parents=True, exist_ok=True)
            a.rename(b)
            done.append((a, b))
    except OSError:
        undo_moves(done)
        raise
    return done


def undo_moves(pairs):
    for a, b in reversed(pairs):
        if Path(b).exists() and not Path(a).exists():
            Path(a).parent.mkdir(parents=True, exist_ok=True)
            Path(b).rename(a)
