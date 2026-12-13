"""Modalità agente: gemma lavora sui file di UNA cartella scelta dall'utente.

Leggere, elencare e cercare sono liberi; scrivere, modificare e lanciare comandi passano dall'approvazione
dell'utente (studiolo.py). Ogni percorso viene risolto dentro la cartella: niente ../ né link che escono.
Nessuna libreria esterna.
"""
import codecs
import difflib
import fnmatch
import os
import re
import shutil
import signal
import subprocess
import threading
from pathlib import Path

import osutil

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".mypy_cache", ".pytest_cache",
             "build", "dist", ".cache", ".idea", ".vscode", "target", ".tox", ".ipynb_checkpoints"}
MAX_READ_CHARS = 40_000
MAX_LIST = 400
MAX_HITS = 120
MAX_FILE_BYTES = 2_000_000

TOOLS = {
    "list_files": {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": (
                "Elenca file e cartelle della cartella di lavoro (o di una sua sottocartella), come albero, con le "
                "dimensioni. Le cartelle di servizio (.git, node_modules, __pycache__, venv, build) sono saltate. "
                "Usalo per primo, per capire com'è fatto il progetto."),
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string", "description": "Sottocartella relativa; vuoto o '.' = tutta la cartella di lavoro"},
                "depth": {"type": "integer", "description": "Profondità massima (predefinita 3)"},
            }},
        },
    },
    "read_file": {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "Legge un file di testo della cartella di lavoro e lo restituisce con i numeri di riga. Per file "
                "lunghi indica start_line ed end_line. Leggi SEMPRE un file prima di modificarlo."),
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string", "description": "Percorso relativo alla cartella di lavoro"},
                "start_line": {"type": "integer", "description": "Prima riga (da 1), facoltativa"},
                "end_line": {"type": "integer", "description": "Ultima riga, facoltativa"},
            }, "required": ["path"]},
        },
    },
    "search_files": {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": (
                "Cerca un testo o un'espressione regolare (Python) dentro i file della cartella di lavoro e "
                "restituisce file:riga: testo. Usalo per trovare dove è definita o usata una funzione, variabile, "
                "messaggio d'errore."),
            "parameters": {"type": "object", "properties": {
                "pattern": {"type": "string", "description": "Testo o regex da cercare"},
                "glob": {"type": "string", "description": "Facoltativo: solo i file che corrispondono, es. *.py o src/*.cpp"},
            }, "required": ["pattern"]},
        },
    },
    "write_file": {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": (
                "Crea un file nuovo (o lo riscrive tutto) con il contenuto dato. Le cartelle mancanti vengono "
                "create. Per cambiare una parte di un file esistente usa edit_file. L'utente deve approvare."),
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string", "description": "Percorso relativo alla cartella di lavoro"},
                "content": {"type": "string", "description": "Contenuto completo del file"},
            }, "required": ["path", "content"]},
        },
    },
    "edit_file": {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": (
                "Modifica un file esistente sostituendo old_text con new_text. old_text deve comparire UNA sola "
                "volta e uguale al carattere (spazi e rientri compresi): copialo da read_file, con qualche riga "
                "intorno se serve a renderlo unico. L'utente deve approvare."),
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string", "description": "Percorso relativo alla cartella di lavoro"},
                "old_text": {"type": "string", "description": "Testo da sostituire, esatto"},
                "new_text": {"type": "string", "description": "Testo nuovo"},
            }, "required": ["path", "old_text", "new_text"]},
        },
    },
    "run_command": {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": (
                "Esegue un comando bash nella cartella di lavoro (compilare, lanciare test, eseguire un programma, "
                "git status...) e restituisce output e codice di uscita. Niente comandi interattivi o che non "
                "finiscono (server, editor): hanno un tempo massimo. L'utente deve approvare."),
            "parameters": {"type": "object", "properties": {
                "command": {"type": "string", "description": "Il comando bash"},
            }, "required": ["command"]},
        },
    },
    "scan_papers": {
        "type": "function",
        "function": {
            "name": "scan_papers",
            "description": (
                "Esamina i PDF (articoli scientifici) di una cartella: per ognuno titolo, anno, DOI o arXiv, numero "
                "di pagine e l'inizio della prima pagina (autori, rivista), più i gruppi di doppioni (file identici, "
                "stesso DOI, stesso titolo). Usalo per riordinare articoli, rinominarli, fare una bibliografia."),
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string", "description": "Sottocartella relativa; vuoto o '.' = tutta la cartella di lavoro"},
            }},
        },
    },
    "move_files": {
        "type": "function",
        "function": {
            "name": "move_files",
            "description": (
                "Rinomina o sposta file e cartelle dentro la cartella di lavoro, tutti insieme (es. i PDF rinominati "
                "come «Autore Anno - Titolo.pdf», o i doppioni messi in una cartella «Doppioni»). Le cartelle "
                "mancanti vengono create; non sovrascrive mai. L'utente approva l'elenco e può annullare. "
                "Non cancella nulla: per togliere doppioni spostali in una cartella a parte."),
            "parameters": {"type": "object", "properties": {
                "moves": {"type": "array", "description": "Gli spostamenti", "items": {"type": "object", "properties": {
                    "from": {"type": "string", "description": "Percorso attuale, relativo"},
                    "to": {"type": "string", "description": "Percorso nuovo, relativo"}}, "required": ["from", "to"]}},
            }, "required": ["moves"]},
        },
    },
}
NAMES = set(TOOLS)
NEEDS_APPROVAL = {"write_file": "edit", "edit_file": "edit", "run_command": "run", "move_files": "edit"}

HINT = """
- MODALITÀ AGENTE: lavori sui file della cartella {root}. Strumenti: list_files, read_file, search_files (liberi),
  write_file, edit_file, run_command (l'utente approva ognuno, e può rifiutare: in quel caso chiedi cosa preferisce).
  Metodo: 1) esplora (list_files, read_file, search_files) prima di toccare qualcosa; 2) fai modifiche piccole e
  mirate con edit_file, copiando old_text esatto da read_file; 3) verifica: compila, esegui o lancia i test con
  run_command e correggi finché funziona; 4) alla fine riassumi in poche righe cosa hai cambiato e come provarlo.
  I percorsi sono relativi alla cartella di lavoro. Non inventare il contenuto dei file: leggili.
  Articoli (PDF): scan_papers dà titolo, anno, DOI e doppioni; per rinominare usa «Cognome primo autore Anno - Titolo
  breve.pdf» (autori dall'inizio della prima pagina) con UN solo move_files per tutti; i doppioni li sposti in
  «Doppioni/», mai cancellati; la bibliografia la scrivi con write_file in un file .bib (chiave Cognome+Anno,
  con doi o eprint quando ci sono; quello che non sai lo ometti, non lo inventi)."""


class AgentError(Exception):
    pass


def resolve(root, rel):
    """Percorso assoluto dentro root, o AgentError se esce dalla cartella."""
    base = Path(root).resolve()
    rel = str(rel or ".").strip()
    if rel.startswith("~"):
        rel = os.path.expanduser(rel)
    p = Path(rel)
    p = (p if p.is_absolute() else base / p).resolve()
    if p != base and base not in p.parents:
        raise AgentError(f"'{rel}' è fuori dalla cartella di lavoro ({base}): non è permesso.")
    return p


def _rel(root, p):
    r = os.path.relpath(p, Path(root).resolve())
    return "." if r == "." else r


def _size(n):
    return f"{n} B" if n < 1024 else f"{n / 1024:.1f} KB" if n < 1024 ** 2 else f"{n / 1024 ** 2:.1f} MB"


def list_files(root, path=".", depth=3):
    base = resolve(root, path)
    if not base.is_dir():
        raise AgentError(f"'{path}' non è una cartella.")
    depth = max(1, min(int(depth or 3), 8))
    lines, count = [], 0

    def walk(d, level, prefix):
        nonlocal count
        try:
            items = sorted(d.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
        except OSError as e:
            lines.append(prefix + f"(illeggibile: {e.strerror})")
            return
        for it in items:
            if count >= MAX_LIST:
                return
            if it.is_dir() and (it.name in SKIP_DIRS or it.name.endswith(".egg-info")):
                lines.append(f"{prefix}{it.name}/ (saltata)")
                continue
            count += 1
            if it.is_dir():
                lines.append(f"{prefix}{it.name}/")
                if level < depth:
                    walk(it, level + 1, prefix + "  ")
            else:
                try:
                    lines.append(f"{prefix}{it.name}  ({_size(it.stat().st_size)})")
                except OSError:
                    lines.append(f"{prefix}{it.name}")
    walk(base, 1, "")
    head = f"Cartella: {_rel(root, base)}\n"
    if count >= MAX_LIST:
        lines.append(f"... (troppi elementi: elenco fermato a {MAX_LIST}; guarda una sottocartella)")
    return head + ("\n".join(lines) or "(vuota)")


def _read_text(p):
    if not p.is_file():
        raise AgentError(f"'{p.name}' non esiste o non è un file.")
    if p.stat().st_size > MAX_FILE_BYTES:
        raise AgentError(f"'{p.name}' è troppo grande ({_size(p.stat().st_size)}).")
    raw = p.read_bytes()
    if b"\0" in raw[:8000]:
        raise AgentError(f"'{p.name}' è un file binario, non testo.")
    return raw.decode("utf-8", errors="replace")


def read_file(root, path, start_line=None, end_line=None):
    p = resolve(root, path)
    lines = _read_text(p).split("\n")
    a = max(1, int(start_line or 1))
    b = min(len(lines), int(end_line or len(lines)))
    out, size = [], 0
    for i in range(a, b + 1):
        s = f"{i:>5}  {lines[i - 1]}"
        size += len(s) + 1
        if size > MAX_READ_CHARS:
            out.append(f"... [troncato: rileggi con start_line={i}]")
            break
        out.append(s)
    return f"File: {_rel(root, p)} (righe {a}-{min(b, a + len(out) - 1)} di {len(lines)})\n" + "\n".join(out)


def search_files(root, pattern, glob=""):
    base = Path(root).resolve()
    try:
        rx = re.compile(pattern)
    except re.error:
        rx = re.compile(re.escape(pattern))
    hits = []
    for d, dirs, files in os.walk(base):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.endswith(".egg-info")]
        for f in sorted(files):
            p = Path(d) / f
            rel = _rel(root, p)
            if glob and not (fnmatch.fnmatch(rel, glob) or fnmatch.fnmatch(f, glob)):
                continue
            try:
                if p.stat().st_size > MAX_FILE_BYTES:
                    continue
                raw = p.read_bytes()
            except OSError:
                continue
            if b"\0" in raw[:8000]:
                continue
            for n, line in enumerate(raw.decode("utf-8", errors="replace").split("\n"), 1):
                if rx.search(line):
                    hits.append(f"{rel}:{n}: {line.strip()[:200]}")
                    if len(hits) >= MAX_HITS:
                        return "\n".join(hits) + f"\n... (fermato a {MAX_HITS} risultati: restringi la ricerca)"
    return "\n".join(hits) or f"Nessun risultato per '{pattern}'."


def diff_text(before, after, name):
    d = difflib.unified_diff((before or "").splitlines(), (after or "").splitlines(),
                             f"a/{name}", f"b/{name}", lineterm="", n=2)
    return "\n".join(d)


def plan_write(root, path, content):
    """Prepara una scrittura senza farla: (percorso assoluto, contenuto prima o None, contenuto dopo)."""
    if not str(path or "").strip():
        raise AgentError("Manca il nome del file (path): richiama lo strumento con path e content.")
    p = resolve(root, path)
    if p.is_dir():
        raise AgentError(f"'{path}' è una cartella.")
    before = _read_text(p) if p.exists() else None
    return p, before, str(content)


def plan_edit(root, path, old, new):
    p = resolve(root, path)
    text = _read_text(p)
    old = str(old)
    n = text.count(old) if old else 0
    if n == 0:
        # spesso il modello sbaglia solo gli spazi in fondo alle righe: cerca le stesse righe ignorandoli
        lines, want = text.split("\n"), [x.rstrip() for x in old.strip("\n").split("\n")]
        spots = [i for i in range(len(lines) - len(want) + 1)
                 if [x.rstrip() for x in lines[i:i + len(want)]] == want] if old.strip() else []
        if len(spots) == 1:
            i = spots[0]
            return p, text, "\n".join(lines[:i] + str(new).strip("\n").split("\n") + lines[i + len(want):])
        raise AgentError("old_text non trovato nel file: rileggi il file con read_file e copia il testo esatto.")
    if n > 1:
        raise AgentError(f"old_text compare {n} volte: aggiungi righe intorno per renderlo unico.")
    return p, text, text.replace(old, str(new), 1)


def apply_write(p, after):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(after, encoding="utf-8")


def restore(root, path, before):
    """Annulla: rimette il contenuto di prima (None = il file non c'era: lo sposta nel cestino)."""
    p = resolve(root, path)
    if before is None:
        if p.exists():
            try:
                from send2trash import send2trash
                send2trash(str(p))
                ok = True
            except Exception:
                ok = subprocess.run(["gio", "trash", str(p)], check=False, capture_output=True).returncode == 0 \
                    if shutil.which("gio") else False
            if not ok:
                # niente cestino (es. /tmp): lo mette da parte invece di cancellarlo
                p.rename(p.with_name(p.name + ".annullato"))
        return
    apply_write(p, before)


def run_command(root, command, timeout=120, on_output=None, register=None, python=None):
    """Esegue il comando nella cartella. Ritorna (codice, output). Con python (l'interprete scelto nelle
    Impostazioni, per esempio un ambiente micromamba) "python", "python3" e "pip" nei comandi sono i suoi."""
    env = dict(os.environ, TERM="dumb", PAGER="cat", GIT_PAGER="cat")
    if python and Path(python).is_file():
        bindir = str(Path(python).parent)
        env["PATH"] = bindir + os.pathsep + env.get("PATH", "")
        env["CONDA_PREFIX"] = str(Path(bindir).parent)
        env.pop("PYTHONHOME", None)
    shell = ["cmd", "/c", command] if osutil.WINDOWS and not shutil.which("bash") else ["bash", "-c", command]
    proc = subprocess.Popen(shell, cwd=str(Path(root).resolve()), stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, **osutil.group_kwargs())
    if register:
        register(proc)
    out = []

    def killer():
        osutil.kill_tree(proc.pid)
    timer = threading.Timer(timeout, killer) if timeout else None
    if timer:
        timer.start()
    try:
        dec = codecs.getincrementaldecoder("utf-8")(errors="replace")
        while True:
            chunk = os.read(proc.stdout.fileno(), 4096)
            if not chunk:
                break
            s = dec.decode(chunk)
            out.append(s)
            if on_output:
                on_output(s)
        rc = proc.wait()
    finally:
        if timer:
            timer.cancel()
    text = "".join(out)
    if timer and rc in (-15, 143) and not timer.is_alive():
        text += f"\n[fermato: più di {timeout} s]"
    return rc, text
