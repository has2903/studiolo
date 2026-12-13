#!/usr/bin/env python3
"""Studiolo: il cuore dell'app, senza finestra.

L'interfaccia è HTML/JS (web/), il Python fa da ponte. La finestra la dà una "shell":
  - shell_gtk.py: GTK4 + WebKitGTK (Linux),
  - shell_webview.py: pywebview (Windows con WebView2, macOS con WebKit; anche Linux senza GTK).
Qui:
  - avvia/ferma il motore Ollama (quello scaricato da Alpaca),
  - fa lo streaming delle risposte da /api/chat,
  - salva le chat in data/chats/*.json,
  - esegue i blocchi di codice quando l'utente preme ▶.
"""
import codecs
import hashlib
import json
import re
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import atexit
import base64
import urllib.request
import urllib.error
import types
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes import NotesIndex  # noqa: E402
from stt import Dictation  # noqa: E402
from imagegen import ImageGen  # noqa: E402
import imagegen as imagegen_mod  # noqa: E402
import pylibs  # noqa: E402
import datafile  # noqa: E402
import datamgr  # noqa: E402
import uninstall as uninstall_mod  # noqa: E402
import updater  # noqa: E402
from version import VERSION  # noqa: E402
import papers  # noqa: E402
import translate  # noqa: E402
import screen  # noqa: E402
import mcp_client  # noqa: E402
import web_tools  # noqa: E402
import agent_tools  # noqa: E402
import models_mgr  # noqa: E402
import backend  # noqa: E402
import research  # noqa: E402
import docs as docmod  # noqa: E402
import pdfutil  # noqa: E402
import osutil  # noqa: E402
import voice as voicemod  # noqa: E402

APP_ID = "io.github.has2903.Studiolo"
FROZEN = getattr(sys, "frozen", False)     # app impacchettata (PyInstaller: Windows, macOS)
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
WEB = ROOT / "web"
# i dati stanno accanto al programma; nell'app impacchettata, nella cartella dei dati del sistema
DATA = models_mgr.APP_HOME / "data" if FROZEN else ROOT / "data"
CHATS = DATA / "chats"
SETTINGS_FILE = DATA / "settings.json"

ALPACA_DATA = Path.home() / ".var/app/com.jeffser.Alpaca/data"


def _engine_defaults():
    """Linux: il motore dell'app (~/.local/share/studiolo, porta 11435) o quello di Alpaca.
    Windows e macOS: l'Ollama ufficiale, con la sua porta e i suoi modelli (lo stesso che usa il suo programma)."""
    if osutil.LINUX:
        return {"host": "http://127.0.0.1:11435",
                "ollama_bin": str(next((p for p in (models_mgr.APP_ENGINE / "bin/ollama",) if p.exists()),
                                       ALPACA_DATA / "ollama_installation/bin/ollama")),
                "models_dir": str(next((p for p in (models_mgr.APP_MODELS,) if p.is_dir()),
                                       ALPACA_DATA / ".ollama/models"))}
    return {"host": "http://127.0.0.1:11434",
            "ollama_bin": str(models_mgr.system_ollama() or ("ollama" + osutil.EXE)),
            "models_dir": os.environ.get("OLLAMA_MODELS") or str(Path.home() / ".ollama/models")}


# opzioni degli strumenti che si possono cambiare in Impostazioni → Strumenti: valore predefinito, minimo, massimo
TOOL_OPTS = {
    "max_tokens": (12288, 1024, 131072),      # lunghezza massima di una risposta (anche di ogni passo di Piano e Agente)
    "tool_rounds": (12, 1, 60),               # strumenti usati di fila in una risposta
    "agent_rounds": (40, 5, 300),             # passaggi dell'agente sui file
    "plan_steps": (8, 2, 20),                 # passi di un piano (un documento ne ha fino a 12, o di più se qui è più alto)
    "notes_k": (5, 1, 20),                    # brani degli appunti per ricerca
    "web_k": (6, 1, 20),                      # risultati per ricerca web
    "web_page_chars": (12000, 2000, 60000),   # testo letto da una pagina web
    "research_queries": (6, 2, 15),           # ricerche della ricerca approfondita
    "research_pages": (10, 3, 40),            # pagine lette dalla ricerca approfondita
    "image_steps": (8, 1, 50),                # passi di generazione di un'immagine
    "autofix_max": (2, 0, 10),                # correzioni automatiche di fila dell'anteprima
    "run_timeout": (120, 5, 3600),            # secondi al massimo per eseguire il codice
}


DEFAULTS = {
    **_engine_defaults(),
    # motore: "ollama" (quello dell'app) oppure "openai" (LM Studio, llama.cpp server, Jan, vLLM… già acceso)
    "backend": "ollama",
    "openai_url": "http://127.0.0.1:1234/v1",
    "openai_key": "",
    "model": "gemma4:26b",
    "system_prompt": "",
    "temperature": 0.7,
    "num_ctx": 16384,
    "keep_alive": "5m",
    "think": False,
    "tools": True,
    "notes_tool": True,
    "images_tool": True,
    "web_tool": False,
    "ask_tool": True,
    "web_key": "",
    "mcp": "",
    "searxng_url": "http://127.0.0.1:8888",
    "dictation_lang": "auto",
    "ui_lang": "it",
    "embed_model": "embeddinggemma",
    "tts_rate": 165,
    "tts_pitch": 50,
    "tts_variant": "",
    "tts_engine": "piper",            # "piper" (naturale, se installata) oppure "espeak"
    "piper_voice": "it_IT-paola-medium",
    "piper_voice_en": "en_US-lessac-medium",
    "stt_model": "large-v3-turbo",
    "chat_zoom": 1,
    "agent_tool": False,
    "last_workdir": "",
    "agents": {},
    "notes_folders": [str(p) for p in (Path.home() / "Documenti", Path.home() / "Progetti") if p.is_dir()]
                     or [str(Path.home() / "Documents")],
    "python": "",
    "theme": "auto",
    **{k: v[0] for k, v in TOOL_OPTS.items()},
}


# file prodotti dal codice che l'utente vuole aprire o salvare
OUTPUT_EXT = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".pdf", ".csv", ".tsv", ".txt", ".md", ".html",
              ".json", ".bib", ".tex", ".zip", ".xml", ".mp3", ".wav", ".mp4", ".gif"}


def default_python():
    env = Path.home() / "micromamba/envs/vision"
    for vision in (env / "bin/python", env / "python.exe"):
        if vision.exists():
            return str(vision)
    return shutil.which("python3") or shutil.which("python") or ("python" if FROZEN else sys.executable)


# librerie riconosciute dagli #include del codice C/C++: nome per pkg-config
CC_LIBS = [  # (include, pacchetti pkg-config, pacchetto Fedora da installare)
    (re.compile(r"#\s*include\s*[<\"]SFML/(Graphics|Window)"), "sfml-graphics sfml-window sfml-system", "SFML-devel"),
    (re.compile(r"#\s*include\s*[<\"]SFML/Audio"), "sfml-audio", "SFML-devel"),
    (re.compile(r"#\s*include\s*[<\"]SDL2?/SDL\.h"), "sdl2", "SDL2-devel"),
    (re.compile(r"#\s*include\s*[<\"]raylib\.h"), "raylib", "raylib-devel"),
    (re.compile(r"#\s*include\s*[<\"]GLFW/"), "glfw3", "glfw-devel"),
    (re.compile(r"#\s*include\s*[<\"]GL/(gl|glew)\.h"), "gl", "mesa-libGL-devel"),
]


def cc_libs(code):
    """Librerie grafiche usate dal codice C/C++: (pacchetti pkg-config, pacchetti Fedora)."""
    hits = [(lib, pkg) for rx, lib, pkg in CC_LIBS if rx.search(code)]
    return " ".join(h[0] for h in hits), " ".join(dict.fromkeys(h[1] for h in hits))


def _cc_cmd(compiler, std, f):
    libs, pkgs = cc_libs(Path(f).read_text(errors="replace"))
    pre = link = ""
    if libs:
        pre = (f'pkg-config --exists {libs} || {{ echo "Manca una libreria usata dal codice. Installala da terminale con:" >&2; '
               f'echo "  sudo dnf install {pkgs}" >&2; exit 127; }}; ')
        link = f" $(pkg-config --cflags --libs {libs})"
    return ["bash", "-c", f'{pre}{compiler} {std} -O2 -Wall -Wextra -o prog "$1" -lm{link} && exec stdbuf -o0 ./prog',
            "_", os.path.basename(f)]


# testi mostrati nell'interfaccia quando la lingua è l'inglese (le chiavi sono i testi italiani, con {segnaposto})
UI_EN = {
    "Riprendo il download di {name}": "Resuming the download of {name}",
    "Tolgo l'estensione da VS Code…": "Removing the VS Code extension…",
    "Fermo il motore…": "Stopping the engine…",
    "Cancello…": "Deleting…",
    "Motore fermato": "Engine stopped",
    "Il motore non si ferma: probabilmente lo tiene acceso il programma Ollama (icona nella barra delle applicazioni o dei menu). Chiudilo da lì, oppure scegli in Impostazioni il motore integrato.":
        "The engine does not stop: the Ollama program is probably keeping it on (its icon in the taskbar or menu bar). Quit it there, or choose the built-in engine in Settings.",
    "chiave non valida": "invalid key",
    "{n} nel cestino ({mb} MB liberati)": "{n} moved to the trash ({mb} MB freed)",
    "Carico il modello in memoria… dopo l'avvio del computer può volerci un minuto.": "Loading the model into memory… right after the computer starts this can take a minute.",
    "Documento": "Document",
    "Controllo di coerenza": "Consistency check",
    "Un revisore legge tutto il documento e cerca contraddizioni, ripetizioni, termini o notazioni diversi, salti tra le sezioni e richieste dell'obiettivo mancanti.":
        "A reviewer reads the whole document and looks for contradictions, repetitions, inconsistent terms or notation, gaps between sections and missing requirements.",
    "Correzioni e montaggio": "Fixes and assembly",
    "Le sezioni con problemi vengono riscritte cambiando solo il necessario; poi le sezioni vengono unite nel documento finale.":
        "Sections with problems are rewritten changing only what's needed; then the sections are joined into the final document.",
    "Revisione non riuscita ({err}): il documento resta com'è.": "Review failed ({err}): the document stays as it is.",
    "Nessun problema di coerenza trovato.": "No consistency problems found.",
    "Trovati {n} problemi in {s} sezioni:": "Found {n} problems in {s} sections:",
    "correggo…": "fixing…",
    " non riuscita ({e})": " failed ({e})",
    " lasciata com'era (la correzione era incompleta)": " left as it was (the fix was incomplete)",
    "Niente da correggere.": "Nothing to fix.",
    "Documento montato: {s} sezioni, {w} parole.": "Document assembled: {s} sections, {w} words.",
    "Pagine {a}–{b}": "Pages {a}–{b}",
    "Pagina {a}": "Page {a}",
    "Legge le pagine {a}–{b} di {total}, ne scrive un riassunto per la mappa e raccoglie ciò che serve per la tua richiesta.":
        "Reads pages {a}–{b} of {total}, writes a summary for the map and collects what your request needs.",
    "Lettura di «{name}»": "Reading «{name}»",
    "{total} pagine, lette in {n} parti da assistenti con il contesto pulito": "{total} pages, read in {n} parts by assistants with a clean context",
    "Scheda: {name}": "Card: {name}",
    "Legge il documento ({pages} pagine) e compila la scheda: riferimento, obiettivo, metodo, dati, risultati con i numeri, limiti, ciò che serve per la tua richiesta.":
        "Reads the document ({pages} pages) and fills in the card: reference, goal, method, data, results with numbers, limits, what your request needs.",
    "Classificazione e confronto": "Classification and comparison",
    "Mette insieme le schede: categorie, tabella di confronto e risultati principali, indicando dove i documenti concordano o sono in contrasto.":
        "Brings the cards together: categories, comparison table and main findings, marking where the documents agree or conflict.",
    "Studio di {n} documenti": "Study of {n} documents",
    "Un assistente nuovo per ogni documento, poi la visione d'insieme": "A fresh assistant for each document, then the overall picture",
    "Confronto non riuscito ({err}).": "Comparison failed ({err}).",
    "Passo {n}": "Step {n}",
    "Impostazioni salvate": "Settings saved",
    'Cartella dei tuoi appunti': 'Your notes folder',
    'Strumento esterno «{n}» non disponibile: {e}': 'External tool «{n}» not available: {e}',
    'servono le librerie per i documenti: installale dalle Impostazioni': 'the document libraries are needed: install them from Settings',
    "nel documento non c'è testo da tradurre": 'there is no text to translate in the document',
    'formato non supportato (Word, PowerPoint, Excel, PDF, testo, Markdown)': 'unsupported format (Word, PowerPoint, Excel, PDF, text, Markdown)',
    'file non trovato tra gli allegati: allega il documento e riprova': 'file not found among the attachments: attach the document and try again',
    'Salvato: {p}': 'Saved: {p}',
    'Il modello ha scritto {n} token senza mostrare nulla: si è incastrato in un ciclo. Riprova (Rigenera) o riformula la domanda.':
        'The model wrote {n} tokens without showing anything: it got stuck in a loop. Try again (Regenerate) or rephrase.',
    'Risposta interrotta: troppo lunga ({n} token).': 'Answer cut: too long ({n} tokens).',
    'Impossibile salvare: {e}': 'Cannot save: {e}',
    'Impossibile aprire: {e}': 'Cannot open: {e}',
    "Spostamenti annullati: i file sono tornati com'erano": 'Moves undone: the files are back as they were',
    '{n} file': '{n} files',
    'Librerie installate: calcoli, dati e documenti sono pronti.': 'Libraries installed: calculations, data and documents are ready.',
    'Il motore si è interrotto senza rispondere (succede quando la scheda video finisce la memoria).': 'The engine stopped without answering (this happens when the graphics card runs out of memory).',
    'Il motore ha finito la memoria: riprovo senza le immagini vecchie…': 'The engine ran out of memory: retrying without the older images…',
    'La scheda video ha finito la memoria. Compatta la chat (📝 nel menu della chat), apri una chat nuova o scegli un contesto più piccolo nelle Impostazioni.': 'The graphics card ran out of memory. Compact the chat (📝 in the chat menu), start a new chat or pick a smaller context in Settings.',
    "Generazione di immagini pronta: accendi 🎨 Immagini.": "Image generation is ready: turn on 🎨 Images.",
    "Installazione non riuscita: {e}": "Installation failed: {e}",
    "Impossibile leggere i modelli: {e}": "Could not read the models: {e}",
    "Impossibile eliminare: {e}": "Could not delete: {e}",
    "Fatto: Studiolo ora usa il suo motore e i suoi modelli, senza Alpaca.": "Done: Studiolo now uses its own engine and models, without Alpaca.",
    "Motore aggiornato a Ollama {tag}.": "Engine updated to Ollama {tag}.",
    "Aggiornamento non riuscito: {e}": "Update failed: {e}",
    "Piper non disponibile ({e}): uso espeak": "Piper not available ({e}): using espeak",
    "espeak-ng non installato": "espeak-ng not installed",
    "manca l'ambiente della voce (studiolo-voice): vedi README": "the voice environment (studiolo-voice) is missing: see README",
    "nessuna voce Piper: scaricane una in Impostazioni → Voce che legge": "no Piper voice: download one in Settings → Reading voice",
    "\n\n*(troppi passaggi con gli strumenti: interrotto)*": "\n\n*(too many tool steps: stopped)*",
    "pagine non valide (il documento ne ha {total})": "invalid pages (the document has {total})",
    "Ricerca approfondita non riuscita: {e}": "Deep research failed: {e}",
    "nessuna cartella di lavoro": "no working folder",
    "(nessuna differenza)": "(no differences)",
    "Impossibile annullare: {e}": "Could not undo: {e}",
    "prompt vuoto": "empty prompt",
    "Linguaggio '{lang}' non eseguibile\n": "Language '{lang}' can't be run\n",
    "Impossibile aprire il PDF: {e}": "Could not open the PDF: {e}",
    "{name}: PDF scansionato, leggo le pagine…": "{name}: scanned PDF, reading the pages…",
    "{name} è protetto da password: aprilo, salvane una copia senza password e allegala di nuovo.":
        "{name} is password-protected: open it, save a copy without the password and attach that.",
    "{name} non sembra un PDF valido, o è danneggiato.": "{name} doesn't look like a valid PDF, or it is damaged.",
    "pdftotext non installato (pacchetto poppler-utils)": "pdftotext is not installed (poppler-utils package)",
    "estrazione troppo lenta": "text extraction took too long",
    "tutti i documenti": "all documents",
    "I modelli li gestisce {name}: scaricali e caricali lì.": "{name} manages the models: download and load them there.",
    "### Categorie": "### Categories",
    "| # | Documento | Metodo | Dati | Risultato chiave | Categorie |": "| # | Document | Method | Data | Key result | Categories |",
    "### Tabella di confronto": "### Comparison table",
    "### Risultati principali": "### Main findings",
    "Altro": "Other",
    "concordano": "agree",
    "⚠ in contrasto": "⚠ disagree",
    "un solo documento": "one document only",
    "pag.": "p.",
    "fonte non indicata": "no source given",
    "«{name}» pag. {pages} ({n} pagine)": "«{name}» p. {pages} ({n} pages)",
    "«{name}» pag. {pages} (1 pagina)": "«{name}» p. {pages} (1 page)",
    "non compare in nessun documento": "does not appear in any document",
}


def load_settings():
    s = dict(DEFAULTS)
    try:
        s.update(json.loads(SETTINGS_FILE.read_text()))
    except (OSError, ValueError):
        pass
    if not s.get("python"):
        s["python"] = default_python()
    return s


def _safe_name(text, limit=60):
    """Un pezzo di nome di file leggibile ovunque (Linux, Windows, macOS)."""
    t = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", str(text or "")).strip(" .")
    t = re.sub(r"\s+", " ", t)[:limit].rstrip(" .")
    return t


def chat_file(cid, chat=None):
    """Il file di una chat. Il nome è leggibile, «2026-12-12 Titolo [codice].json»; il codice (l'id) resta in fondo
    perché il programma la ritrova da lì. Con chat dato: il nome che deve avere ora (il titolo può essere cambiato)."""
    cid = re.sub(r"[^\w-]", "", str(cid))
    old = CHATS / f"{cid}.json"
    found = old if old.exists() else next(iter(sorted(CHATS.glob(f"* [[]{cid}].json"))), None)
    if chat is None:
        return found or old
    t0 = next((m.get("time") for m in chat.get("messages") or [] if m.get("time")), None)
    if found and found != old and re.match(r"\d{4}-\d\d-\d\d ", found.name):
        day = found.name[:10]                         # la data resta quella di quando è nata la chat
    else:
        day = time.strftime("%Y-%m-%d", time.localtime((t0 / 1000) if t0 else time.time()))
    title = _safe_name(chat.get("title")) or "Chat"
    return CHATS / f"{day} {title} [{cid}].json"


def migrate_chat_files():
    """Chat salvate con il vecchio nome (solo il codice): rinominate con data e titolo."""
    for f in list(CHATS.glob("*.json")):
        if " [" in f.name:
            continue
        try:
            c = json.loads(f.read_text())
            new = chat_file(c["id"], c)
            if new.exists() and new.stat().st_mtime >= f.stat().st_mtime:
                f.unlink()               # una versione più recente c'è già col nome nuovo
            else:
                f.replace(new)
        except Exception:
            continue


def save_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1))
    tmp.replace(path)


class Engine:
    """Gestisce il processo Ollama che avviamo noi (se non ce n'è già uno)."""

    def __init__(self, settings):
        self.settings = settings
        self.proc = None

    def url(self, path):
        return self.settings["host"].rstrip("/") + path

    def alive(self, timeout=1.0):
        try:
            with urllib.request.urlopen(self.url("/api/version"), timeout=timeout) as r:
                return json.loads(r.read()).get("version", "?")
        except Exception:
            return None

    @staticmethod
    def close_alpaca():
        """Chiude Alpaca (e il suo motore) se è aperto: due app sulla stessa GPU riempiono la VRAM."""
        try:
            ps = subprocess.run(["flatpak", "ps", "--columns=application"], capture_output=True,
                                text=True, timeout=10).stdout
        except Exception:
            return False
        if "com.jeffser.Alpaca" not in ps.split():
            return False
        subprocess.run(["flatpak", "kill", "com.jeffser.Alpaca"], capture_output=True, timeout=15)
        for _ in range(40):  # aspetta che il suo Ollama liberi la porta e la VRAM
            time.sleep(0.25)
            out = subprocess.run(["flatpak", "ps", "--columns=application"], capture_output=True,
                                 text=True, timeout=10).stdout
            if "com.jeffser.Alpaca" not in out.split():
                break
        time.sleep(1)
        return True

    def ensure(self):
        """Ritorna (ok, messaggio)."""
        closed = self.close_alpaca()
        ok, text = self._ensure()
        return ok, (text + " · Alpaca chiusa" if closed else text)

    def port_engines(self, foreign_only=False):
        """Processi "ollama serve" sulla nostra porta (Linux), anche avviati da un'altra finestra di Studiolo."""
        port = self.settings["host"].split("://", 1)[-1].rsplit(":", 1)[-1]
        out = []
        if not Path("/proc").is_dir():
            return out
        for d in Path("/proc").iterdir():
            if not d.name.isdigit():
                continue
            try:
                cmd = (d / "cmdline").read_bytes().split(b"\0")
                if len(cmd) < 2 or not cmd[0].endswith(b"ollama") or cmd[1] != b"serve":
                    continue
                env = (d / "environ").read_bytes().split(b"\0")
                host = next((e[12:].decode() for e in env if e.startswith(b"OLLAMA_HOST=")), "127.0.0.1:11434")
                if host.rsplit(":", 1)[-1] == port:
                    out.append(int(d.name))
            except OSError:
                continue
        return out

    def stop_any(self):
        """Ferma il motore sulla nostra porta, chiunque l'abbia avviato (anche un'altra finestra di Studiolo).
        Linux: i processi "ollama serve" da /proc; ovunque: chi è in ascolto sulla porta (netstat su Windows, lsof)."""
        self.stop()
        port = self.settings["host"].split("://", 1)[-1].rsplit(":", 1)[-1]
        me = os.getpid()
        for pid in set(self.port_engines()) | set(osutil.pids_on_port(port)):
            if pid != me:
                osutil.kill_pid(pid)
        for _ in range(40):
            if not self.alive(0.3):
                return True
            time.sleep(0.25)
        return not self.alive(0.3)

    def foreign_engines(self):
        """Processi "ollama serve" sulla nostra porta che non usano il motore scelto nelle impostazioni
        (per esempio quello di Alpaca rimasto acceso da un avvio precedente)."""
        port = self.settings["host"].split("://", 1)[-1].rsplit(":", 1)[-1]
        want = os.path.realpath(self.settings["ollama_bin"])
        out = []
        if not Path("/proc").is_dir():      # solo Linux: altrove non c'è Alpaca da sostituire
            return out
        for d in Path("/proc").iterdir():
            if not d.name.isdigit() or (self.proc and int(d.name) == self.proc.pid):
                continue
            try:
                cmd = (d / "cmdline").read_bytes().split(b"\0")
                if len(cmd) < 2 or not cmd[0].endswith(b"ollama") or cmd[1] != b"serve":
                    continue
                env = (d / "environ").read_bytes().split(b"\0")
                host = next((e[12:].decode() for e in env if e.startswith(b"OLLAMA_HOST=")), "127.0.0.1:11434")
                if host.rsplit(":", 1)[-1] != port:
                    continue
                if os.path.realpath(d / "exe") != want:
                    out.append(int(d.name))
            except OSError:
                continue
        return out

    def stop_foreign(self):
        pids = self.foreign_engines()
        for pid in pids:
            osutil.kill_pid(pid)   # tutto il gruppo (anche i llama-server figli) se il motore ne è il capo
        for _ in range(40):
            if not pids or not self.alive(0.3):
                break
            time.sleep(0.25)
        return bool(pids)

    def _ensure(self):
        if self.foreign_engines():
            # un motore diverso da quello scelto (di solito quello di Alpaca) occupa la porta: lo sostituiamo
            self.stop_foreign()
        v = self.alive()
        if v:
            return True, f"Ollama {v} (già attivo)"
        binary = self.settings["ollama_bin"]
        if not Path(binary).exists():
            found = models_mgr.system_ollama()
            if not found:
                return False, f"Motore Ollama non trovato: {binary} (installalo da ollama.com/download o scegli un altro motore nelle Impostazioni)"
            binary = self.settings["ollama_bin"] = str(found)
        env = dict(os.environ)
        hostport = self.settings["host"].split("://", 1)[-1]
        env["OLLAMA_HOST"] = hostport
        env["OLLAMA_MODELS"] = self.settings["models_dir"]
        env.setdefault("OLLAMA_FLASH_ATTENTION", "1")
        logf = DATA / "ollama.log"
        if logf.exists() and logf.stat().st_size > 1_000_000:
            # tiene solo l'ultimo pezzo del registro, che altrimenti cresce a ogni avvio
            tail = logf.read_bytes()[-200_000:]
            logf.write_bytes(tail)
        log = open(logf, "ab")
        # nuova sessione: alla chiusura uccidiamo tutto il gruppo (anche llama-server)
        self.proc = subprocess.Popen([binary, "serve"], env=env, stdout=log, stderr=log,
                                     **osutil.group_kwargs())
        for _ in range(60):
            time.sleep(0.25)
            v = self.alive()
            if v:
                return True, f"Ollama {v} avviato"
            if self.proc.poll() is not None:
                return False, "Ollama si è chiuso subito: vedi data/ollama.log"
        return False, "Ollama non risponde: vedi data/ollama.log"

    def model_blobs(self, name):
        """I file grandi (pesi, proiettore, bozza) di un modello Ollama installato in locale."""
        n, _, tag = name.partition(":")
        parts = n.split("/")
        if len(parts) == 1:
            parts = ["registry.ollama.ai", "library"] + parts
        elif "." not in parts[0]:
            parts = ["registry.ollama.ai"] + parts
        root = Path(self.settings.get("models_dir") or Path.home() / ".ollama/models")
        try:
            layers = json.loads((root / "manifests" / Path(*parts) / (tag or "latest")).read_text())["layers"]
        except (OSError, ValueError, KeyError):
            return []
        return [root / "blobs" / l["digest"].replace(":", "-") for l in layers if l.get("size", 0) > 50_000_000]

    def loaded(self, name):
        try:
            with urllib.request.urlopen(self.url("/api/ps"), timeout=3) as r:
                return any(m.get("name") == name or m.get("model") == name for m in json.load(r).get("models", []))
        except Exception:
            return None

    def prefetch(self, name, stop=lambda: False):
        """Prima domanda con il modello non in memoria: legge i suoi file in sequenza nella cache del disco.
        È molto più veloce dei salti di mmap con cui il motore leggerebbe a pezzi i pesi che restano sulla CPU."""
        blobs = [b for b in self.model_blobs(name) if b.exists()]
        try:
            avail = next(int(l.split()[1]) * 1024 for l in open("/proc/meminfo") if l.startswith("MemAvailable:"))
        except (OSError, StopIteration, ValueError):
            return
        if not blobs or sum(b.stat().st_size for b in blobs) > avail * 0.8:
            return
        for b in blobs:
            with open(b, "rb", buffering=0) as f:
                while not stop() and f.read(16 << 20):
                    pass

    def stop(self):
        if self.proc and self.proc.poll() is None:
            osutil.kill_tree(self.proc.pid)
            try:
                self.proc.wait(timeout=8)
            except Exception:
                osutil.kill_tree(self.proc.pid, hard=True)
        self.proc = None


MADE_RE = re.compile(r"(?:File dell'immagine: |percorso, leggibile da run_python: )(\S+?)(?=[)\s]|$)")

def made_files(messages):
    """Percorsi dei file (immagini generate, documenti) che gli strumenti di un passo hanno creato."""
    out = []
    for m in messages:
        if m.get("role") == "tool" and isinstance(m.get("content"), str):
            for f in MADE_RE.findall(m["content"]):
                if f not in out:
                    out.append(f)
    return out



class Studio:
    """Tutta la logica dell'app. Una shell (shell_gtk.py, shell_webview.py) ne fa una sottoclasse e fornisce
    la finestra: _post_js, open_uri, trash, downloads_dir, ask_folder, ask_open, ask_save, export_pdf_to."""

    def __init__(self):
        self.settings = load_settings()
        self.engine = Engine(self.settings)
        self.backend = backend.Backend(self.settings, self.engine)
        self.streams = {}  # request id -> {"resp": HTTPResponse | None, "stop": bool}
        self.runs = {}     # run id -> Popen
        self.notes = NotesIndex(DATA / "notes_index.json", embed=self._embed)
        self.docs = docmod.DocStore(DATA / "docs")
        self.dictation = Dictation()
        self.voice = voicemod.VoiceEngine(self.settings.get("stt_model") or "large-v3-turbo")
        self.voice.on_said = self._on_said
        self.voice.on_error = lambda e: self.send("toast", text=e)
        self.conv = None
        self.imagegen = ImageGen(DATA / "images")
        self.mcp = mcp_client.Manager(log=lambda s: print(s, file=sys.stderr))
        atexit.register(self.mcp.stop_all)

    # ---------- comunicazione con la pagina ----------
    def send(self, kind, **payload):
        payload["kind"] = kind
        # solo ASCII (gli accenti come \u00e8): alcune webview contano la lunghezza in byte e tagliano lo script
        self._post_js("window.fromBackend(%s)" % json.dumps(payload))

    def index_uri(self):
        return (WEB / "index.html").as_uri() + "?lang=" + str(self.settings.get("ui_lang") or "it")

    def is_internal(self, uri):
        """I link esterni si aprono nel browser (o nell'app predefinita), non dentro l'app."""
        # data: è l'anteprima delle app nel pannello ⧉ (le risposte del modello non possono contenere link data:)
        return uri.startswith(WEB.as_uri()) or uri.startswith(("about:", "data:"))

    # da fornire nella shell
    def _post_js(self, js):                 # esegue js nella pagina, dal thread della finestra
        raise NotImplementedError

    def open_uri(self, uri):
        """Link web nel browser, file con l'app predefinita del sistema."""
        if uri.startswith("file:"):
            from urllib.parse import unquote, urlparse
            path = unquote(urlparse(uri).path)
            if sys.platform == "win32":
                os.startfile(path.lstrip("/") if re.match(r"^/[A-Za-z]:", path) else path)  # noqa: S606
                return
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])
            return
        import webbrowser
        webbrowser.open(uri)

    def trash(self, path):
        try:
            from send2trash import send2trash
            send2trash(str(path))
        except ImportError:      # senza send2trash: in una cartella "cestino" dei dati, mai cancellato davvero
            (DATA / "cestino").mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), str(DATA / "cestino" / Path(path).name))

    def do_open_link(self, msg):
        uri = str(msg.get("uri", ""))
        if uri and not self.is_internal(uri):
            self.open_uri(uri)

    def downloads_dir(self):
        d = Path.home() / "Downloads"
        return d if d.is_dir() else Path.home()

    def ask_folder(self, title, start, done):          # done(percorso) solo se scelto
        raise NotImplementedError

    def ask_open(self, title, start, kinds, done):     # kinds: {"PDF": ["pdf"]}
        raise NotImplementedError

    def ask_save(self, name, done, cancel=False):  # cancel: done(None) se si annulla
        raise NotImplementedError

    def export_pdf_to(self, path):                    # stampa la pagina in PDF; alla fine manda "print_done"
        raise NotImplementedError

    def handle_message(self, text):
        """Un messaggio dalla pagina (JSON con "op")."""
        try:
            msg = json.loads(text)
        except Exception:
            return

        handler = getattr(self, "do_" + msg.get("op", ""), None)
        if handler:
            try:
                handler(msg)
            except Exception as e:  # mai far cadere l'app per un errore del ponte
                self.send("error", text=f"{type(e).__name__}: {e}")

    # ---------- operazioni ----------
    def opt(self, key):
        """Opzione di uno strumento, riportata nei limiti (vuota o sbagliata = predefinita)."""
        d, lo, hi = TOOL_OPTS[key]
        try:
            v = self.settings.get(key)
            return d if v is None or v == "" else max(lo, min(hi, int(v)))
        except (TypeError, ValueError):
            return d

    def do_init(self, msg):
        s = dict(self.settings)
        self.send("settings", settings=s, version=VERSION,
                  defaults={**{k: v[0] for k, v in TOOL_OPTS.items()}, "python": default_python()},
                  limits={k: v[1:] for k, v in TOOL_OPTS.items()})
        self.send_chats()
        self.send("memories", memories=self.memories())
        ok, why = self.imagegen.available()
        self.send("imagegen", ok=ok, text=why)

        def work():
            ok, text = self.backend.ensure()
            self.send("engine", ok=ok, text=self._engine_text(text), backend=self.settings.get("backend", "ollama"))
            if ok:
                self.do_models({})
                self._resume_pulls()
        threading.Thread(target=work, daemon=True).start()
        self.send("notes_status", text=self.notes.status, building=False)
        if self.settings.get("notes_folders"):
            self.do_notes_reindex({})

    def do_notes_add_folder(self, msg):
        """Primo avvio: una cartella di appunti scelta con la finestra del sistema, aggiunta e indicizzata."""
        def done(p):
            folders = list(self.settings.get("notes_folders") or [])
            if str(p) not in folders:
                folders.append(str(p))
            self.settings["notes_folders"] = folders
            save_json(SETTINGS_FILE, self.settings)
            self.send("settings_patch", settings={"notes_folders": folders})
            self.do_notes_reindex({})
        self.ask_folder(self.ui("Cartella dei tuoi appunti"), str(Path.home()), done)

    def do_notes_reindex(self, msg):
        if self.notes.building:
            return

        def work():
            prog = lambda t: self.send("notes_status", text=t, building=True)  # noqa: E731
            prog("aggiorno l'indice…")
            try:
                self.notes.build(self.settings.get("notes_folders") or [], prog)
            except Exception as e:
                self.notes.status = f"errore indice: {e}"
            self.send("notes_status", text=self.notes.status, building=False)
        threading.Thread(target=work, daemon=True).start()

    def do_model_status(self, msg):
        """Il motore risponde? Quali modelli sono in memoria? (solo lettura: non carica niente)"""
        def work():
            ok = bool(self.engine.alive(timeout=2)) if not self.backend.openai else True
            loaded = None
            if ok and not self.backend.openai:
                try:
                    with urllib.request.urlopen(self.engine.url("/api/ps"), timeout=3) as r:
                        loaded = [m.get("name") or m.get("model") for m in json.load(r).get("models", [])]
                except Exception:
                    loaded = None
            self.send("model_status", ok=ok, loaded=loaded, pinned=self.settings.get("keep_alive") in (-1, "-1", "-1m"))
        threading.Thread(target=work, daemon=True).start()

    def do_models(self, msg):
        def work():
            try:
                self.send("models", models=self.backend.models())
            except Exception as e:
                self.send("error", text=self.ui("Impossibile leggere i modelli: {e}", e=e))
        threading.Thread(target=work, daemon=True).start()

    def _embed(self, texts, query):
        """Vettori per la ricerca negli appunti per significato (modello di embedding di Ollama)."""
        model = self.settings.get("embed_model") or "embeddinggemma"
        if "embeddinggemma" in model:  # questo modello vuole il tipo di testo davanti
            texts = [("task: search result | query: " if query else "title: none | text: ") + t for t in texts]
        try:
            return self.backend.embed(model, texts)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise RuntimeError(f"manca il modello {model}: scaricalo da ⚙ Gestisci modelli") from None
            raise

    # ---------- gestione modelli e motore (models_mgr.py) ----------
    def do_models_info(self, msg):
        def work():
            try:
                if self.backend.openai:      # i modelli li scarica e li carica il server (LM Studio, llama.cpp…)
                    self.send("models_info", external=True, name=self.backend.name(), url=self.backend.base(),
                              models=[{"name": m} for m in self.backend.models()], suggested=[])
                    return
                self.send("models_info", **models_mgr.info(self.engine.url, self.settings, self.engine.alive()))
            except Exception as e:
                self.send("models_info", error=str(e))
        threading.Thread(target=work, daemon=True).start()

    pulls = {}

    def do_model_pull(self, msg):
        if self.backend.openai:
            self.send("toast", text=self.ui("I modelli li gestisce {name}: scaricali e caricali lì.", name=self.backend.name()))
            return
        name = str(msg.get("name", "")).strip()
        if not name or name in self.pulls:
            return
        self.pulls[name] = {"stop": False}
        self._pending_pull(name, True)

        def work():
            last = [0.0]

            def prog(status, done, total):
                now = time.monotonic()
                if now - last[0] > 0.3 or status == "success":
                    last[0] = now
                    self.send("model_pull", name=name, status=status, done=done, total=total)
            try:
                ok = models_mgr.pull(self.engine.url, name, prog, lambda: self.pulls[name]["stop"])
                self.send("model_pull", name=name, finished=True, ok=ok, status="scaricato" if ok else "annullato")
            except Exception as e:
                self.send("model_pull", name=name, finished=True, ok=False, status=f"errore: {e}")
            if self._closing:
                return      # l'app si sta chiudendo: il download resta in sospeso e riparte al prossimo avvio
            self._pending_pull(name, False)
            self.pulls.pop(name, None)
            self.do_models({})
            self.do_models_info({})
        threading.Thread(target=work, daemon=True).start()

    _closing = False

    def _pending_pull(self, name, on):
        """Download non finiti (app chiusa a metà): il motore tiene i pezzi già scaricati, al prossimo avvio si riprende."""
        cur = [n for n in self.settings.get("pending_pulls") or [] if n != name]
        if on:
            cur.append(name)
        if cur != (self.settings.get("pending_pulls") or []):
            self.settings["pending_pulls"] = cur
            save_json(SETTINGS_FILE, self.settings)

    def _resume_pulls(self):
        if self.backend.openai:
            return
        for name in list(self.settings.get("pending_pulls") or []):
            if name not in self.pulls:
                self.send("toast", text=self.ui("Riprendo il download di {name}", name=name))
                self.do_model_pull({"name": name})

    def do_model_pull_stop(self, msg):
        if msg.get("name") in self.pulls:
            self.pulls[msg["name"]]["stop"] = True

    def do_model_delete(self, msg):
        if self.backend.openai:
            self.send("toast", text=self.ui("I modelli li gestisce {name}: scaricali e caricali lì.", name=self.backend.name()))
            return
        try:
            models_mgr.delete(self.engine.url, msg["name"])
            self.send("toast", text=f"Eliminato: {msg['name']}")
        except Exception as e:
            self.send("toast", text=self.ui("Impossibile eliminare: {e}", e=e))
        self.do_models({})
        self.do_models_info({})

    # ---------- motore e modello a mano (pallino accanto al modello) ----------
    def _keep_alive(self):
        k = self.settings.get("keep_alive", "5m")
        if isinstance(k, str) and k.strip().lstrip("-").isdigit():
            k = int(k)          # "-1" dalle Impostazioni: Ollama vuole il numero (o una durata con l'unità)
        return k if k not in ("", None) else "5m"

    PINNED = -1      # keep_alive: resta in memoria finché non lo si toglie

    def do_engine_start(self, msg):
        def work():
            ok, text = self.backend.ensure()
            self.send("engine", ok=ok, text=self._engine_text(text), backend=self.settings.get("backend", "ollama"))
            if ok:
                self.do_models({})
            self.do_model_status({})
        threading.Thread(target=work, daemon=True).start()

    def do_engine_stop(self, msg):
        def work():
            if self.backend.openai:
                self.send("toast", text=self.ui("Il motore è {name}: si ferma da lì.", name=self.backend.name()))
                return
            self.settings["keep_alive"] = "5m"        # con il motore spento non c'è niente da tenere in memoria
            save_json(SETTINGS_FILE, self.settings)
            self.send("settings_patch", settings={"keep_alive": "5m"})
            stopped = self.engine.stop_any()
            if not stopped:
                time.sleep(1)
                stopped = self.engine.stop_any()
            if stopped:
                self.send("engine", ok=False, text=self.ui("Motore fermato"), backend=self.settings.get("backend", "ollama"))
            else:
                # resta acceso (di solito lo riavvia il programma Ollama): lo stato dice la verità, il perché in un avviso
                self.send("engine", ok=True, text=self._engine_text(f"Ollama {self.engine.alive() or ''}".strip()),
                          backend=self.settings.get("backend", "ollama"))
                self.send("toast", text=self.ui(
                    "Il motore non si ferma: probabilmente lo tiene acceso il programma Ollama (icona nella barra delle "
                    "applicazioni o dei menu). Chiudilo da lì, oppure scegli in Impostazioni il motore integrato."), ms=12000)
            self.do_model_status({})
        threading.Thread(target=work, daemon=True).start()

    def do_model_load(self, msg):
        """Carica il modello e lo tiene in memoria finché non lo si toglie (anche tra una domanda e l'altra)."""
        name = str(msg.get("name") or self.settings.get("model") or "")
        def work():
            if self.backend.openai:
                self.send("toast", text=self.ui("I modelli li gestisce {name}: scaricali e caricali lì.", name=self.backend.name()))
                return
            ok, text = self.backend.ensure()
            if not ok:
                self.send("engine", ok=False, text=self._engine_text(text))
                self.do_model_status({})
                return
            self.settings["keep_alive"] = self.PINNED   # anche ogni domanda lo lascia lì
            save_json(SETTINGS_FILE, self.settings)
            self.send("settings_patch", settings={"keep_alive": self.PINNED})
            self.send("model_status", ok=True, loaded=None, loading=name)
            try:
                req = urllib.request.Request(self.engine.url("/api/generate"), headers={"Content-Type": "application/json"},
                                             data=json.dumps({"model": name, "keep_alive": self.PINNED,
                                                              "options": {"num_ctx": int(self.settings.get("num_ctx", 16384))}}).encode())
                urllib.request.urlopen(req, timeout=600).read()
                self.send("toast", text=self.ui("{name} è in memoria e ci resta finché non lo togli", name=name))
            except Exception as e:
                self.send("toast", text=self.ui("Caricamento non riuscito: {e}", e=e))
            self.do_model_status({})
        threading.Thread(target=work, daemon=True).start()

    def do_model_release(self, msg):
        """Toglie il modello dalla memoria e torna allo scarico automatico (5 minuti dopo l'ultima risposta)."""
        name = str(msg.get("name") or self.settings.get("model") or "")
        def work():
            self.settings["keep_alive"] = "5m"
            save_json(SETTINGS_FILE, self.settings)
            self.send("settings_patch", settings={"keep_alive": "5m"})
            if not self.backend.openai:
                try:
                    models_mgr.unload(self.engine.url, name)
                except Exception as e:
                    self.send("toast", text=f"Errore: {e}")
            self.do_model_status({})
        threading.Thread(target=work, daemon=True).start()

    def do_model_unload(self, msg):
        if self.backend.openai:
            self.send("toast", text=self.ui("I modelli li gestisce {name}: scaricali e caricali lì.", name=self.backend.name()))
            return
        def work():
            try:
                models_mgr.unload(self.engine.url, msg["name"])
            except Exception as e:
                self.send("toast", text=f"Errore: {e}")
            self.do_models_info({})
        threading.Thread(target=work, daemon=True).start()

    def _restart_engine(self, log):
        """Riavvia il motore con le impostazioni nuove, se l'abbiamo avviato noi; altrimenti vale dal prossimo avvio."""
        log("Riavvio il motore…")
        self.engine.stop()
        self.engine.stop_foreign()
        ok, text = self.engine.ensure()
        self.send("engine", ok=ok, text=self._engine_text(text))
        if ok:
            self.do_models({})

    def do_model_search(self, msg):
        """Cerca modelli aperti: libreria di Ollama e GGUF su Hugging Face (in parallelo)."""
        q, seq, page = (msg.get("q") or "").strip(), msg.get("seq"), int(msg.get("page") or 1)
        where = msg.get("source") or "all"

        def work():
            res, errors, more = [], [], False
            g = models_mgr.gpu()
            vram, ram = (g["total"] / 1024 if g else 0), models_mgr.ram_gb()

            def oll():
                nonlocal more
                try:
                    r, more = models_mgr.search_ollama(q, page)
                    res.extend(r)
                except Exception as e:
                    errors.append(f"ollama.com: {e}")

            def hf():
                try:
                    if q and page == 1:
                        res.extend(models_mgr.search_hf(q))
                except Exception as e:
                    errors.append(f"Hugging Face: {e}")
            ts = [threading.Thread(target=f) for f, ok in ((oll, where in ("all", "ollama")), (hf, where in ("all", "hf"))) if ok]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
            self.send("model_search", seq=seq, q=q, page=page, results=res, more=more, errors=errors,
                      vram=round(vram, 1), ram=round(ram, 1))
        threading.Thread(target=work, daemon=True).start()

    def do_model_variants(self, msg):
        name, source = msg.get("name", ""), msg.get("source")

        def work():
            try:
                vs = models_mgr.hf_variants(name) if source == "hf" else models_mgr.ollama_variants(name)
                g = models_mgr.gpu()
                vram, ram = (g["total"] / 1024 if g else 0), models_mgr.ram_gb()
                for v in vs:
                    v["fit"] = models_mgr.fit(v.get("usage"), vram, ram)
                self.send("model_variants", name=name, source=source, variants=vs)
            except Exception as e:
                self.send("model_variants", name=name, source=source, variants=[], error=str(e))
        threading.Thread(target=work, daemon=True).start()

    def do_engine_standalone(self, msg):
        def log(t, *_):
            self.send("engine_job", text=self._engine_text(t))

        def work():
            try:
                new = models_mgr.make_standalone(self.settings, log)
                self.settings.update(new)
                save_json(SETTINGS_FILE, self.settings)
                self._restart_engine(log)
                self.send("engine_job", text=self.ui("Fatto: Studiolo ora usa il suo motore e i suoi modelli, senza Alpaca."), done=True)
            except Exception as e:
                self.send("engine_job", text=self._engine_text(f"Non riuscito: {e}"), done=True, error=True)
            self.do_models_info({})
        threading.Thread(target=work, daemon=True).start()

    def do_engine_check(self, msg):
        def work():
            try:
                tag, url, size = models_mgr.latest_version()
                self.send("engine_latest", version=tag, url=url, size=size, current=self.engine.alive())
            except Exception as e:
                self.send("engine_latest", error=str(e))
        threading.Thread(target=work, daemon=True).start()

    engine_job_stop = False

    def do_engine_update(self, msg):
        self.engine_job_stop = False

        def log(t, done=0, total=0):
            self.send("engine_job", text=self._engine_text(t), done_bytes=done, total=total)

        def work():
            try:
                tag, url, size = models_mgr.latest_version()
                if not url:
                    raise RuntimeError("nessun pacchetto Linux nell'ultima versione")
                binary = models_mgr.update_engine(url, size, log, lambda: self.engine_job_stop)
                self.settings["ollama_bin"] = binary
                save_json(SETTINGS_FILE, self.settings)
                self._restart_engine(log)
                self.send("engine_job", text=self.ui("Motore aggiornato a Ollama {tag}.", tag=tag), done=True)
            except Exception as e:
                self.send("engine_job", text=self._engine_text(self.ui("Aggiornamento non riuscito: {e}", e=e)), done=True, error=True)
            self.do_models_info({})
        threading.Thread(target=work, daemon=True).start()

    def do_data_file(self, msg):
        """CSV/Excel/ODS/JSON allegato: si salva e si descrive con le prime righe grezze (gemma lo analizza con Python)."""
        def work():
            name = msg.get("name", "dati.csv")
            try:
                path = datafile.store(DATA / "files", name, base64.b64decode(msg["data"]))
                py = self.settings.get("python") or default_python()
                if path.suffix.lower() in datafile.DOC_EXT:
                    info = datafile.doc_text(path, py)
                    if info.get("error") == "pandas":
                        self.send("data_file", name=name, need_libs=True)
                    elif info.get("error"):
                        self.send("data_file", name=name, error=info["error"])
                    else:
                        self.send("data_file", name=name, path=str(path), text=datafile.describe_doc(name, path, info["text"]),
                                  chars=len(info["text"]))
                    return
                info = datafile.preview(path, py)
                if info.get("error") == "pandas":
                    self.send("data_file", name=name, need_libs=True)
                elif info.get("error"):
                    self.send("data_file", name=name, error=info["error"])
                else:
                    self.send("data_file", name=name, path=str(path), text=datafile.describe(name, path, info),
                              rows=info.get("rows"), cols=len(info.get("columns", [])))
            except Exception as e:
                self.send("data_file", name=name, error=str(e))
        threading.Thread(target=work, daemon=True).start()

    def do_pylibs_info(self, msg):
        def work():
            info = pylibs.probe(self.settings.get("python") or default_python())
            self.send("pylibs", missing=[pylibs.LIBS[m] for m in info.get("missing", [])], error=info.get("error"))
        threading.Thread(target=work, daemon=True).start()

    def do_pylibs_install(self, msg):
        """Librerie per calcoli, dati e documenti nell'interprete di run_python (avanzamento nella finestra dei modelli)."""
        self.engine_job_stop = False

        def work():
            try:
                before = self.settings.get("python") or default_python()
                py = pylibs.install(before, lambda t: self.send("engine_job", text=t), lambda: self.engine_job_stop)
                if py != before:
                    self.settings["python"] = py
                    save_json(SETTINGS_FILE, self.settings)
                    self.send("settings_patch", settings={"python": py})
                self.send("pylibs", missing=[])
                self.send("engine_job", text=self.ui("Librerie installate: calcoli, dati e documenti sono pronti."), done=True)
            except Exception as e:
                self.send("engine_job", text=self.ui("Installazione non riuscita: {e}", e=e), done=True, error=True)
        threading.Thread(target=work, daemon=True).start()

    def do_imagegen_install(self, msg):
        """🎨 non installata: scarica il programma per questo sistema e i modelli (avanzamento nella finestra dei modelli)."""
        self.engine_job_stop = False

        def log(t, done=0, total=0):
            self.send("engine_job", text=t, done_bytes=done, total=total)

        def work():
            try:
                imagegen_mod.install(log, lambda: self.engine_job_stop)
                ok, why = self.imagegen.available()
                self.send("imagegen", ok=ok, text=why)
                self.send("engine_job", text=self.ui("Generazione di immagini pronta: accendi 🎨 Immagini."), done=True)
            except Exception as e:
                self.send("engine_job", text=self.ui("Installazione non riuscita: {e}", e=e), done=True, error=True)
        threading.Thread(target=work, daemon=True).start()

    def do_engine_job_stop(self, msg):
        self.engine_job_stop = True

    def do_save_settings(self, msg):
        keys = ("backend", "openai_url", "openai_key")
        before = [self.settings.get(k) for k in keys]
        new = dict(msg.get("settings", {}))
        new.pop("pending_pulls", None)      # lo tiene solo il programma: la pagina ne ha una copia vecchia
        self.settings.update(new)
        save_json(SETTINGS_FILE, self.settings)
        if [self.settings.get(k) for k in keys] != before:      # motore cambiato: ci si ricollega e si rileggono i modelli
            def work():
                ok, text = self.backend.ensure()
                self.send("engine", ok=ok, text=self._engine_text(text), backend=self.settings.get("backend", "ollama"))
                if ok:
                    self.do_models({})
            threading.Thread(target=work, daemon=True).start()
        if not msg.get("quiet"):
            self.send("toast", text=self.ui("Impostazioni salvate"))

    def list_chats(self):
        out = []
        for f in CHATS.glob("*.json"):
            try:
                c = json.loads(f.read_text())
                out.append({"id": c["id"], "title": c.get("title", "Chat"), "updated": c.get("updated", 0),
                            "group": c.get("group") or "", "workdir": c.get("workdir") or ""})
            except Exception:
                continue
        return sorted(out, key=lambda c: c["updated"], reverse=True)

    # ---------- categorie di chat ----------
    GROUPS_FILE = DATA / "groups.json"

    def groups(self):
        try:
            return json.loads(self.GROUPS_FILE.read_text())
        except Exception:
            return []

    def send_chats(self):
        self.send("chats", chats=self.list_chats(), groups=self.groups())

    def do_groups_save(self, msg):
        """Elenco delle categorie: [{id, name, collapsed}]. Le chat di una categoria eliminata tornano senza categoria."""
        groups = [{"id": str(g["id"]), "name": str(g.get("name") or "Categoria")[:80], "collapsed": bool(g.get("collapsed"))}
                  for g in msg.get("groups", []) if g.get("id")]
        save_json(self.GROUPS_FILE, groups)
        ids = {g["id"] for g in groups}
        for f in CHATS.glob("*.json"):
            try:
                c = json.loads(f.read_text())
            except Exception:
                continue
            if c.get("group") and c["group"] not in ids:
                c["group"] = ""
                save_json(f, c)
        self.send_chats()

    def do_chat_group(self, msg):
        """Sposta una chat in una categoria ("" = nessuna), senza cambiarne la data."""
        f = chat_file(msg['id'])
        if f.exists():
            c = json.loads(f.read_text())
            c["group"] = msg.get("group") or ""
            save_json(f, c)
        self.send_chats()

    def do_chat_set_compact(self, msg):
        """Aggiunge il riassunto della compattazione a una chat salvata, senza toccarne i messaggi."""
        f = chat_file(msg['id'])
        if not f.exists():
            return
        c = json.loads(f.read_text())
        if not c.get("messages") or int(msg["compact"].get("upto", 0)) > len(c["messages"]):
            return
        msg["compact"]["count"] = (c.get("compact") or {}).get("count", 0) + 1
        c["compact"], c["ctx_used"] = msg["compact"], 0
        save_json(f, c)

    def do_load_chat(self, msg):
        f = chat_file(msg['id'])
        if f.exists():
            self.send("chat", chat=json.loads(f.read_text()))

    def do_save_chat(self, msg):
        chat = msg["chat"]
        f = chat_file(chat["id"])
        if not chat.get("messages") and f.exists():
            # protezione: mai sostituire una chat con messaggi con una versione vuota o senza messaggi
            try:
                if json.loads(f.read_text()).get("messages"):
                    return
            except Exception:
                pass
        chat["updated"] = time.time()
        if "group" not in chat and f.exists():
            try:  # la categoria è decisa dalla barra laterale: non va persa salvando
                chat["group"] = json.loads(f.read_text()).get("group", "")
            except Exception:
                pass
        new = chat_file(chat["id"], chat)       # nome leggibile: data, titolo e codice
        save_json(new, chat)
        cid = new.name.rsplit("[", 1)[-1][:-6]
        for old in [CHATS / f"{cid}.json", *CHATS.glob(f"* [[]{cid}].json")]:
            if old.exists() and old != new:
                old.unlink()                  # il titolo è cambiato (o era il nome vecchio): un file solo per chat
        self.send_chats()

    # ---------- memoria permanente ----------
    MEM_FILE = DATA / "memories.json"

    def memories(self):
        try:
            return json.loads(self.MEM_FILE.read_text())
        except (OSError, ValueError):
            return []

    def add_memory(self, fact):
        mems = self.memories()
        if fact not in [m["text"] for m in mems]:
            mems.append({"id": uuid.uuid4().hex[:8], "text": fact, "time": time.time()})
            save_json(self.MEM_FILE, mems)
        self.send("memories", memories=mems)

    def do_memories(self, msg):
        self.send("memories", memories=self.memories())

    def do_add_memory(self, msg):
        if msg.get("text", "").strip():
            self.add_memory(msg["text"].strip())

    def do_delete_memory(self, msg):
        mems = [m for m in self.memories() if m["id"] != msg["id"]]
        save_json(self.MEM_FILE, mems)
        self.send("memories", memories=mems)

    # ---------- titolo automatico ----------
    def do_make_title(self, msg):
        def work():
            body = {
                "model": msg["model"], "stream": False, "think": False,
                "keep_alive": self._keep_alive(),
                "options": {"temperature": 0.2, "num_predict": 24, "num_ctx": 4096},
                "messages": [{"role": "user", "content":
                              "Scrivi un titolo di massimo 5 parole, nella lingua della domanda, per una chat "
                              "che inizia così. Rispondi SOLO con il titolo, senza virgolette né punto finale.\n\n"
                              f"Domanda: {msg['user'][:1500]}\n\nRisposta: {msg['assistant'][:800]}"}],
            }
            try:
                title = self.backend.chat_once(body, timeout=60)["message"]["content"]
            except Exception:
                return
            title = title.strip().splitlines()[0].strip(" \"'*#.") if title.strip() else ""
            if title:
                self.send("title", id=msg["id"], title=title[:70])
        threading.Thread(target=work, daemon=True).start()

    # ---------- ricerca in tutte le chat ----------
    def do_search_chats(self, msg):
        q = msg.get("q", "").strip().lower()
        out = []
        if len(q) >= 2:
            for f in CHATS.glob("*.json"):
                try:
                    c = json.loads(f.read_text())
                except Exception:
                    continue
                for m in c.get("messages", []):
                    txt = m.get("content") or ""
                    i = txt.lower().find(q)
                    if i >= 0:
                        a = max(0, i - 50)
                        out.append({"id": c["id"], "title": c.get("title", "Chat"), "updated": c.get("updated", 0),
                                    "snippet": ("…" if a else "") + txt[a:i + len(q) + 70].replace("\n", " ") + "…"})
                        break
        out.sort(key=lambda c: c["updated"], reverse=True)
        self.send("search_results", q=msg.get("q", ""), results=out[:50])

    # ---------- lettura ad alta voce ----------
    speaker = None

    def _piper_voice(self, lang, msg=None):
        """Percorso della voce Piper da usare, o None se va usato espeak."""
        engine = (msg or {}).get("tts_engine") or self.settings.get("tts_engine", "piper")
        if engine != "piper" or not voicemod.available():
            return None
        name = (msg or {}).get("piper_voice") or self.settings.get("piper_voice") or "it_IT-paola-medium"
        if lang == "en":
            en = self.settings.get("piper_voice_en") or "en_US-lessac-medium"
            name = en if voicemod.voice_path(en).exists() else name
        p = voicemod.voice_path(name)
        return p if p.exists() else None

    @staticmethod
    def _sentences(text):
        parts = re.split(r"(?<=[.!?;:])\s+|\n+", text)
        out, cur = [], ""
        for x in parts:
            x = x.strip()
            if not x:
                continue
            cur = (cur + " " + x).strip()
            if len(cur) > 40:
                out.append(cur)
                cur = ""
        if cur:
            out.append(cur)
        return out

    speak_id = None

    def _on_said(self, last_id):
        if self.conv and self.conv.running and last_id == getattr(self, "conv_last_say", None):
            # gemma ha detto tutto quello che c'era in coda: l'app decide se tornare ad ascoltare
            # (risposta finita) o aspettare altre frasi (sta ancora scrivendo)
            self.conv.speaking = False
            self.conv.paused = True
            self.send("conv_said")
        if self.speak_id is not None and last_id == self.speak_id:
            sid, self.speak_id = self.speak_msg_id, None
            self.send("speak_end", id=sid)

    def _answer_lang(self, text):
        """Le istruzioni interne sono in italiano e gemma tende a seguirle: se l'utente scrive in inglese, lo diciamo
        chiaro, per la risposta e per tutto ciò che vede (titoli dei passi, sezioni)."""
        if self._lang_of(f" {text} ") == "en":
            return ("\n\nTHE USER WRITES IN ENGLISH: write all your output in English (answer, headings, step titles), "
                    "even though these instructions are in Italian, and cite pages as (p. N).")
        return ""

    @staticmethod
    def _lang_of(text):
        it_words = sum(text.lower().count(w) for w in (" il ", " che ", " di ", " è ", " per ", " una ", " non "))
        en_words = sum(text.lower().count(w) for w in (" the ", " is ", " and ", " of ", " to ", " that "))
        return "en" if en_words > it_words else "it"

    def do_speak(self, msg):
        self.do_speak_stop({})
        text = msg.get("text", "")
        voice = msg.get("lang") or self._lang_of(text)
        pv = self._piper_voice(voice, msg)
        if pv:
            # voce naturale: Piper, frase per frase (la prima parte subito)
            try:
                speed = min(max(int(msg.get("tts_rate", self.settings.get("tts_rate", 165)) or 165), 80), 450) / 165
                last = None
                for sent in self._sentences(text):
                    last = self.voice.say(sent, pv, speed)
                self.speak_msg_id, self.speak_id = msg.get("id"), last
                if last is None:
                    self.send("speak_end", id=msg.get("id"))
                return
            except Exception as e:
                self.send("toast", text=self.ui("Piper non disponibile ({e}): uso espeak", e=e))
        if not shutil.which("espeak-ng"):
            self.send("speak_end", id=msg.get("id"), error=self.ui("espeak-ng non installato"))
            return
        # velocità (parole al minuto), tono (0-99) e timbro (variante di espeak-ng, es. "f3", "Andrea");
        # il tasto "Ascolta" delle Impostazioni li passa nel messaggio per provarli prima di salvare
        cfg = {k: msg.get(k, self.settings.get(k, DEFAULTS[k])) for k in ("tts_rate", "tts_pitch", "tts_variant")}
        rate = min(max(int(cfg["tts_rate"] or 165), 80), 450)
        pitch = min(max(int(cfg["tts_pitch"] if cfg["tts_pitch"] != "" else 50), 0), 99)
        variant = re.sub(r"[^A-Za-z0-9_]", "", str(cfg["tts_variant"] or ""))
        if variant and not (Path("/usr/share/espeak-ng-data/voices/!v") / variant).exists():
            variant = ""
        self.speaker = subprocess.Popen(["espeak-ng", "-v", voice + ("+" + variant if variant else ""),
                                         "-s", str(rate), "-p", str(pitch), "--stdin"], stdin=subprocess.PIPE,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)
        p = self.speaker
        try:
            p.stdin.write(text)
            p.stdin.close()
        except Exception:
            pass

        def wait():
            p.wait()
            self.send("speak_end", id=msg.get("id"))
        threading.Thread(target=wait, daemon=True).start()

    def do_speak_stop(self, msg):
        if self.speaker and self.speaker.poll() is None:
            self.speaker.terminate()
        self.speaker = None
        if self.speak_id is not None:
            self.speak_id = None
            self.voice.stop()

    # ---------- voci Piper ----------
    def do_voices_info(self, msg):
        self.send("voices_info", available=voicemod.available(), installed=voicemod.installed_voices(),
                  voices=[{"name": n, "desc": d} for n, (_, d) in voicemod.PIPER_VOICES.items()])

    def do_voice_download(self, msg):
        name = msg.get("name")
        if name not in voicemod.PIPER_VOICES:
            return

        def work():
            try:
                voicemod.download_voice(name, lambda d, t: self.send("voice_download", name=name, done=d, total=t))
                self.send("voice_download", name=name, finished=True)
            except Exception as e:
                self.send("voice_download", name=name, finished=True, error=str(e))
            self.do_voices_info({})
        threading.Thread(target=work, daemon=True).start()

    # ---------- 🎙 conversazione a voce a mani libere ----------
    def do_conv_start(self, msg):
        if not voicemod.available():
            self.send("conv", state="errore", error=self.ui("manca l'ambiente della voce (studiolo-voice): vedi README"))
            return
        if self.conv and self.conv.running:
            return
        pv = self._piper_voice("it")
        if not pv:
            self.send("conv", state="errore", error=self.ui("nessuna voce Piper: scaricane una in Impostazioni → Voce che legge"))
            return
        self.voice.warm(pv)   # carica Whisper e la voce mentre inizi a parlare
        self.conv_lang = self.settings.get("dictation_lang", "auto")

        def on_utt(wav):
            self.send("conv", state="trascrivo")
            try:
                r = self.voice.transcribe(wav, self.conv_lang)
            except Exception as e:
                r = {"error": str(e)}
            finally:
                wav.unlink(missing_ok=True)
            if not (self.conv and self.conv.running):
                return
            text = (r.get("text") or "").strip()
            # frasi vuote o rumori ("Grazie.", "...") non partono
            if not text or len(re.sub(r"[^\w]", "", text)) < 2:
                self.conv.paused = False
                self.send("conv", state="ascolto")
                return
            self.send("conv_text", text=text, lang=r.get("lang"), error=r.get("error"))

        def on_barge():
            self.voice.stop()
            self.send("conv_barge")
        def on_utt_async(wav):
            # trascrive in un altro thread: il microfono continua a essere letto (e scartato) intanto
            self.conv.paused = True
            threading.Thread(target=on_utt, args=(wav,), daemon=True).start()
        self.conv = voicemod.Conversation(lambda st: self.send("conv", state=st), on_utt_async, on_barge)
        try:
            self.conv.start()
        except Exception as e:
            self.conv = None
            self.send("conv", state="errore", error=f"microfono: {e}")

    def do_conv_say(self, msg):
        """Una frase della risposta da dire (arriva man mano che gemma scrive)."""
        if not (self.conv and self.conv.running):
            return
        pv = self._piper_voice(msg.get("lang") or "it")
        if not pv or not msg.get("text", "").strip():
            return
        self.conv.speaking = True
        self.conv_last_say = self.voice.say(msg["text"], pv, min(max(int(self.settings.get("tts_rate", 165) or 165), 80), 450) / 165)
        self.send("conv", state="parlo")

    def do_conv_listen(self, msg):
        """La risposta è finita senza nulla da dire (o con errore): si torna ad ascoltare."""
        if self.conv and self.conv.running:
            self.conv.paused = False
            if not self.conv.speaking:
                self.send("conv", state="ascolto")

    def do_conv_pause(self, msg):
        if self.conv:
            self.conv.paused = True

    def do_conv_stop(self, msg):
        if self.conv:
            self.conv.stop()
            self.conv = None
        self.voice.stop()
        self.send("conv", state="spento")

    def do_delete_chat(self, msg):
        f = chat_file(msg['id'])
        left = []
        if f.exists():
            try:
                left = datamgr.only_used_by(DATA, msg["id"])   # prima di toglierla: dopo nessuno li nomina più
            except Exception:
                left = []
            # nel cestino, non cancellazione definitiva
            self.trash(f)
        self.send_chats()
        if left:
            self.send("chat_files_left", id=msg["id"], items=[{"path": i["path"], "name": i["name"], "size": i["size"]} for i in left])

    # ---------- crediti Tavily rimasti (🌐 e Impostazioni) ----------
    def do_web_quota(self, msg):
        key = str(msg.get("key") if msg.get("key") is not None else self.settings.get("web_key", "")).strip()
        if not key.startswith("tvly-"):
            self.send("web_quota", engine="")
            return
        cache = getattr(self, "_quota_cache", None)
        if cache and cache[0] == key and time.time() - cache[1] < 15 and not msg.get("force"):
            self.send("web_quota", engine="Tavily", **cache[2])
            return
        def work():
            try:
                q = web_tools.tavily_usage(key)
                self._quota_cache = (key, time.time(), q)
                self.send("web_quota", engine="Tavily", **q)
            except Exception as e:
                code = getattr(e, "code", None)
                self.send("web_quota", engine="Tavily", error=self.ui("chiave non valida") if code == 401 else str(e))
        threading.Thread(target=work, daemon=True).start()

    # ---------- aggiornamenti dell'app ----------
    def do_update_check(self, msg):
        """All'avvio (se non spento nelle Impostazioni) o dal pulsante: c'è una release più nuova?"""
        manual = bool(msg.get("manual"))
        if not manual and self.settings.get("update_check") is False:
            return

        def work():
            try:
                info = updater.check(ROOT, FROZEN)
            except Exception as e:
                if manual:
                    self.send("update_info", error=str(e), current=VERSION)
                return
            self._update = info
            if info or manual:
                self.send("update_info", info=info, current=VERSION)
        threading.Thread(target=work, daemon=True).start()

    def do_update_start(self, msg):
        info = getattr(self, "_update", None)
        if not info:
            return
        self._update_stop = False

        def work():
            prog = lambda d, t: self.send("update_progress", done=d, total=t)  # noqa: E731
            try:
                updater.prepare(info, ROOT, FROZEN, prog, lambda: self._update_stop)
            except InterruptedError:
                self.send("update_progress", cancelled=True)
                return
            except Exception as e:
                self.send("update_progress", error=str(e), url=info.get("url", ""))
                return
            self.send("update_progress", ready=True)
            time.sleep(1.5)
            try:
                self.shutdown()
            finally:
                os._exit(0)
        threading.Thread(target=work, daemon=True).start()

    def do_update_stop(self, msg):
        self._update_stop = True

    # ---------- disinstallare Studiolo, scegliendo cosa tenere ----------
    def do_uninstall_info(self, msg):
        def work():
            try:
                items = uninstall_mod.inventory(ROOT, DATA, self.settings, FROZEN)
                self.send("uninstall_info", items=items, frozen=bool(FROZEN))
            except Exception as e:
                self.send("uninstall_info", items=[], error=str(e))
        threading.Thread(target=work, daemon=True).start()

    def do_uninstall(self, msg):
        """Toglie le parti scelte (quelle fisse sempre), poi chiude l'app; il programma sparisce dopo la chiusura."""
        keys = set(msg.get("keys") or [])

        def work():
            items = uninstall_mod.inventory(ROOT, DATA, self.settings, FROZEN)
            keys.update(i["key"] for i in items if i["fixed"])
            log = lambda t: self.send("uninstall_progress", text=t)
            log(self.ui("Tolgo l'estensione da VS Code…"))
            try:
                b = self._vsix()
                for _, c in b.editors():
                    if b.installed(c):
                        b.uninstall(c)
            except Exception:
                pass
            log(self.ui("Fermo il motore…"))
            try:
                self.imagegen.stop()
                self.engine.stop_any() if keys & {"models", "engine", "program"} else self.engine.stop()
            except Exception:
                pass
            prog = next((i for i in items if i["key"] == "program"), None)
            saved = ""
            if prog and "program" in keys and "data" not in keys and Path(prog["paths"][0]) in DATA.resolve().parents:
                # da sorgente i dati stanno dentro la cartella del programma: se li tieni, li mettiamo al sicuro
                dest = Path.home() / "Studiolo - dati salvati"
                k = 2
                while dest.exists():
                    dest = Path.home() / f"Studiolo - dati salvati ({k})"
                    k += 1
                shutil.move(str(DATA), str(dest))
                saved = str(dest)
            log(self.ui("Cancello…"))
            uninstall_mod.remove_now(items, keys, keep={"program"})
            later = prog["paths"] if prog and "program" in keys else []
            uninstall_mod.remove_after_exit(later, also_empty=[models_mgr.APP_HOME])
            self.send("uninstall_done", saved=saved, program=bool(later))
            time.sleep(4)                    # il tempo di leggere il messaggio
            try:
                self.shutdown()
            finally:
                os._exit(0)
        threading.Thread(target=work, daemon=True).start()

    # ---------- Studiolo in VS Code: l'estensione si installa da qui ----------
    def do_vscode_status(self, msg):
        def work():
            try:
                b = self._vsix()
                found = b.editors()
                eds = [n for n, _ in found]
                inst = [n for n, c in found if b.installed(c)]
            except Exception:
                eds, inst = [], []
            self.send("vscode_status", editors=eds, installed=inst)
        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def _vsix():
        import importlib.util
        spec = importlib.util.spec_from_file_location("build_vsix", ROOT / "vscode" / "build_vsix.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def do_vscode_uninstall(self, msg):
        """Toglie l'estensione da ogni editor in cui è installata."""
        def work():
            try:
                b = self._vsix()
                done = []
                for n, c in b.editors():
                    if b.installed(c):
                        b.uninstall(c)
                        done.append(n)
                self.send("vscode_uninstall", ok=True, editors=done)
            except Exception as e:
                self.send("vscode_uninstall", ok=False, error=str(e))
            self.do_vscode_status({})
        threading.Thread(target=work, daemon=True).start()

    def do_vscode_install(self, msg):
        """Costruisce l'estensione per questa copia di Studiolo (sorgente o app impacchettata) e la installa."""
        def work():
            try:
                b = self._vsix()
                if FROZEN:
                    exe = Path(sys.executable)
                    vsix = b.build(folder=ROOT, cmd=[exe, "--vscode"], data=DATA, out_dir=models_mgr.APP_HOME / "vscode")   # non /tmp: VS Code in Flatpak non vede il /tmp del sistema
                else:
                    vsix = b.build(folder=ROOT, out_dir=models_mgr.APP_HOME / "vscode")   # non /tmp: VS Code in Flatpak non vede il /tmp del sistema
                eds = b.editors()
                pick = next((c for n, c in eds if n == msg.get("editor")), None)
                name = b.install(vsix, pick)
                self.send("vscode_install", ok=True, editor=name)
            except Exception as e:
                self.send("vscode_install", ok=False, error=str(e))
        threading.Thread(target=work, daemon=True).start()

    # ---------- 🗂 Dati: cosa c'è nella cartella dei dati e cosa si può togliere ----------
    def do_data_info(self, msg):
        def work():
            try:
                self.send("data_info", **datamgr.info(DATA))
            except Exception as e:
                self.send("toast", text=f"Errore: {e}")
        threading.Thread(target=work, daemon=True).start()

    def do_data_trash(self, msg):
        """Nel cestino del sistema (mai cancellato per sempre): solo allegati, documenti, file creati, indici, registro."""
        n, size = 0, 0
        for path in msg.get("paths") or []:
            p = datamgr.removable(DATA, path)
            if not p or not p.exists():
                continue
            try:
                size += datamgr.size_of(p)
                self.trash(p)
                n += 1
            except Exception as e:
                self.send("toast", text=f"Errore: {e}")
        if n:
            self.send("toast", text=self.ui("{n} nel cestino ({mb} MB liberati)", n=n, mb=round(size / 1e6, 1)))
        if msg.get("refresh", True):
            self.do_data_info({})

    def do_data_open(self, msg):
        """Mostra la cartella dei dati (o una sua parte) nel gestore dei file."""
        p = Path(msg.get("path") or DATA).resolve()
        if p != DATA.resolve() and DATA.resolve() not in p.parents:
            return
        self.open_uri((p if p.is_dir() else p.parent).as_uri())

    # ---------- chat con strumenti ----------
    TRANSLATE_TOOL = {
        "type": "function",
        "function": {
            "name": "translate_document",
            "description": (
                "Traduce un intero documento allegato (Word, PowerPoint, Excel, PDF, testo, Markdown) in un'altra "
                "lingua mantenendo il formato, e lo dà all'utente come file da aprire o salvare (un PDF diventa un "
                "Word). Usalo quando l'utente chiede di tradurre un file: path è il percorso del file allegato."),
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string", "description": "Percorso del file, come indicato nel messaggio"},
                "target_language": {"type": "string", "description": "Lingua di arrivo, es. inglese, francese"},
            }, "required": ["path", "target_language"]},
        },
    }
    LANG_CODES = {"inglese": "en", "english": "en", "italiano": "it", "italian": "it", "francese": "fr", "french": "fr",
                  "tedesco": "de", "german": "de", "spagnolo": "es", "spanish": "es", "portoghese": "pt", "cinese": "zh",
                  "giapponese": "ja", "russo": "ru", "arabo": "ar", "olandese": "nl", "polacco": "pl", "rumeno": "ro"}

    def _translate_call(self, rid, args, st, body):
        path, lang = str(args.get("path", "")).strip().strip("`"), str(args.get("target_language", "")).strip()
        self.send("tool_start", rid=rid, tool="translate", code=Path(path).name, lang=lang, path=path)

        def fail(why):
            self.send("tool_end", rid=rid, code=1, error=why)
            return {"role": "tool", "tool_name": "translate_document", "content": f"Errore: {why}"}
        p = Path(path).expanduser()
        allowed = [DATA / "files", DATA / "outputs"] + ([Path(st["workdir"])] if st.get("workdir") else [])
        if not (p.is_file() and any(p.resolve().is_relative_to(a.resolve()) for a in allowed)):
            return fail(self.ui("file non trovato tra gli allegati: allega il documento e riprova"))
        if p.suffix.lower() not in translate.EXT or not lang:
            return fail(self.ui("formato non supportato (Word, PowerPoint, Excel, PDF, testo, Markdown)"))
        py = self.settings.get("python") or default_python()
        model = body.get("model") or self.settings.get("model")

        def ask(prompt, schema):
            b = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False, "think": False,
                 "format": schema, "keep_alive": self._keep_alive(),
                 "options": {"temperature": 0.2, "num_ctx": 16384}}
            with self.backend.chat(b, timeout=900) as resp:
                return "".join(d.get("message", {}).get("content", "") for d in resp)
        try:
            segs, ext = translate.extract(p, py)
            if not segs:
                return fail(self.ui("nel documento non c'è testo da tradurre"))
            done = translate.translate_segments(
                segs, lang, ask, on_progress=lambda a, b: self.send("tool_progress", rid=rid, step=a, total=b),
                should_stop=lambda: st["stop"])
            code = self.LANG_CODES.get(lang.lower(), lang.lower()[:2])
            outdir = DATA / "outputs" / uuid.uuid4().hex[:8]
            outdir.mkdir(parents=True, exist_ok=True)
            out = outdir / translate.out_name(p, code)
            translate.write(p, ext, done, out, py)
        except ModuleNotFoundError:
            self.send("pylibs", missing=["python-docx", "python-pptx", "openpyxl"])
            return fail(self.ui("servono le librerie per i documenti: installale dalle Impostazioni"))
        except (pdfutil.PdfError, RuntimeError, OSError, ValueError) as e:
            return fail(str(e))
        item = {"name": out.name, "file": str(out), "size": out.stat().st_size}
        self.send("tool_end", rid=rid, code=0, images=[item], segments=len(segs))
        return {"role": "tool", "tool_name": "translate_document", "content": (
            f"Fatto: {len(segs)} pezzi di testo tradotti in {lang}. Il file «{out.name}» è già mostrato all'utente con i "
            "pulsanti Apri e Salva" + (" (dal PDF è diventato un documento Word)" if ext == ".pdf" else "") +
            ". Dillo in una frase; non ricopiare la traduzione nella chat.")}

    # ---------- 🔌 strumenti esterni (MCP) ----------
    def _mcp_servers(self):
        try:
            return mcp_client.parse_config(self.settings.get("mcp", ""))
        except mcp_client.McpError:
            return {}

    def _mcp_prepare(self, body):
        self.mcp.configure(self._mcp_servers())
        before = dict(self.mcp.errors)
        tools = self.mcp.ensure()
        for name, err in self.mcp.errors.items():
            if before.get(name) != err:
                self.send("toast", text=self.ui("Strumento esterno «{n}» non disponibile: {e}", n=name, e=err))
        names = {t["function"]["name"] for t in body.get("tools", [])}
        body.setdefault("tools", []).extend(t for t in tools if t["function"]["name"] not in names)

    def _mcp_call(self, rid, key, args, st):
        entry = self.mcp.tools[key]
        info = {"tool": "mcp", "code": entry["tool"]["name"], "server": entry["server"],
                "args": json.dumps(args, ensure_ascii=False, indent=1)[:20000]}

        def reply(text):
            return {"role": "tool", "tool_name": key, "content": text}
        approved_by = "auto"
        if self.mcp.needs_approval(key) and not st.get("auto", {}).get("mcp"):
            ev = threading.Event()
            st["approve"] = {"event": ev, "answer": None}
            self.send("tool_start", rid=rid, approve="mcp", preview=info["args"], **info)
            while not ev.wait(0.3):
                if st["stop"]:
                    break
            ans = st.pop("approve", {}).get("answer") or {"choice": "no"}
            if ans["choice"] == "no":
                why = str(ans.get("reason") or "").strip()
                self.send("tool_end", rid=rid, code=1, denied=True, error=why)
                return reply("L'utente ha RIFIUTATO questa azione" + (f", con questo motivo: {why}" if why else "") +
                             ". Non riprovarla uguale: chiedi o proponi un'alternativa.")
            if ans["choice"] == "always":
                st.setdefault("auto", {})["mcp"] = True
            approved_by = ans["choice"]
        else:
            self.send("tool_start", rid=rid, **info)
        try:
            text, is_error = self.mcp.call(key, args, timeout=float(self.opt("run_timeout")) + 60)
        except mcp_client.McpError as e:
            self.send("tool_end", rid=rid, code=1, error=str(e))
            return reply(f"Errore: {e}")
        self.send("tool_end", rid=rid, code=1 if is_error else 0, output=text[:6000], approved=approved_by)
        return reply(("Errore dello strumento: " if is_error else "") + text)

    def do_mcp_test(self, msg):
        def work():
            try:
                servers = mcp_client.parse_config(msg.get("text", ""))
            except mcp_client.McpError as e:
                self.send("mcp_test", error=str(e))
                return
            self.send("mcp_test", servers=mcp_client.Manager().test(servers))
        threading.Thread(target=work, daemon=True).start()

    TOOLS = {"plan": {
        "type": "function",
        "function": {
            "name": "create_plan",
            "description": (
                "Per un compito IMPEGNATIVO con più parti (una relazione, un progetto di codice con più file, "
                "un'analisi in più fasi, lo studio di più argomenti, un confronto ampio): lo divide in passi che vengono "
                "svolti uno dopo l'altro, ognuno da un assistente nuovo con il contesto pulito e gli stessi strumenti. "
                "Ogni assistente vede SOLO l'obiettivo generale, il brief del suo passo e i risultati dei passi "
                "precedenti: per questo ogni brief deve essere dettagliato e autosufficiente (cosa fare, dati e vincoli "
                "da rispettare, file o fonti da usare, che forma deve avere il risultato). Alla fine ricevi i risultati "
                "di tutti i passi e scrivi tu la risposta finale. Per un TESTO LUNGO da consegnare (report, relazione, "
                "tesina, articolo, manuale) usa tipo='documento': ogni passo con sezione=true scrive una sezione, "
                "poi un revisore controlla la coerenza del tutto e il documento viene montato e mostrato all'utente. "
                "NON usarlo per domande semplici o risposte brevi."),
            "parameters": {
                "type": "object",
                "properties": {
                    "goal": {"type": "string", "description": "L'obiettivo complessivo, con tutti i requisiti dell'utente"},
                    "tipo": {"type": "string", "enum": ["lavoro", "documento"],
                             "description": "'documento' se il risultato è un testo lungo scritto a sezioni, altrimenti 'lavoro'"},
                    "steps": {"type": "array", "description": "Almeno 2 passi in ordine, di solito non più di 8",
                              "items": {"type": "object", "properties": {
                                  "title": {"type": "string", "description": "Titolo breve del passo (per un documento: il titolo della sezione)"},
                                  "brief": {"type": "string", "description": "Istruzioni dettagliate e autosufficienti per chi svolge il passo"},
                                  "sezione": {"type": "boolean", "description": "Solo per tipo='documento': true se il passo scrive una sezione del testo finale, false se prepara (ricerche, calcoli)"}},
                                  "required": ["title", "brief"]}},
                },
                "required": ["goal", "steps"],
            },
        },
    }, "python": {
        "type": "function",
        "function": {
            "name": "run_python",
            "description": (
                "Esegue codice Python 3 in un ambiente isolato (senza rete, file di casa in sola lettura) "
                "e restituisce stdout e stderr. Librerie: numpy, scipy, sympy (calcolo simbolico), pandas, "
                "matplotlib, openpyxl, python-docx, python-pptx, pypdf. Usalo per OGNI calcolo non banale "
                "(numeri, unità di misura, matrici, equazioni, statistica, verifiche) invece di stimare, e "
                "per i grafici (plt.show() mostra la figura all'utente). Stampa sempre i risultati con print()."),
            "parameters": {
                "type": "object",
                "properties": {"code": {"type": "string", "description": "Codice Python completo da eseguire"}},
                "required": ["code"],
            },
        },
    }, "notes": {
        "type": "function",
        "function": {
            "name": "search_notes",
            "description": (
                "Cerca negli appunti, dispense e documenti personali dell'utente (file locali) e "
                "restituisce i brani più pertinenti con il percorso del file. Usalo quando l'utente "
                "chiede dei suoi appunti, corsi, documenti o quando la risposta potrebbe trovarsi lì. "
                "La ricerca è per parole chiave: se non trovi nulla, riprova con sinonimi o termini "
                "in inglese/italiano. Cita i file usati."),
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "Parole chiave da cercare"}},
                "required": ["query"],
            },
        },
    }, "memory": {
        "type": "function",
        "function": {
            "name": "save_memory",
            "description": (
                "Salva un'informazione duratura sull'utente (studi, preferenze, progetti, come vuole le "
                "risposte) che deve valere in TUTTE le chat future. Usalo quando l'utente chiede di "
                "ricordare qualcosa o dice un fatto stabile su di sé. Una frase breve per ricordo."),
            "parameters": {
                "type": "object",
                "properties": {"fact": {"type": "string", "description": "Il fatto da ricordare, in una frase"}},
                "required": ["fact"],
            },
        },
    }, "images": {
        "type": "function",
        "function": {
            "name": "generate_image",
            "description": (
                "Genera un'immagine (foto, illustrazione, disegno, logo, sfondo...) da una descrizione "
                "testuale con un modello locale e la mostra all'utente. Usalo quando l'utente chiede di "
                "creare, disegnare o generare un'immagine. NON usarlo per grafici di dati (usa run_python) "
                "o diagrammi (usa mermaid/svg). Il prompt va scritto in INGLESE, dettagliato: soggetto, "
                "ambiente, stile (photo, watercolor, 3D render, flat illustration...), luce, inquadratura, "
                "colori. Le scritte da far comparire nell'immagine vanno tra virgolette."),
            "parameters": {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string", "description": "Descrizione dettagliata in inglese"},
                    "format": {"type": "string", "enum": ["quadrata", "orizzontale", "verticale"],
                               "description": "Formato: quadrata 1024x1024 (predefinito), orizzontale 1216x832, verticale 832x1216"},
                    "seed": {"type": "integer", "description": "Facoltativo: stesso seed e prompt danno la stessa immagine"},
                },
                "required": ["prompt"],
            },
        },
    }, "ask": {
        "type": "function",
        "function": {
            "name": "ask_user",
            "description": (
                "Fa una domanda all'utente mostrandogli delle opzioni cliccabili, e aspetta la risposta. "
                "Usalo SOLO (1) quando la richiesta è ambigua e la risposta cambia davvero il risultato "
                "(argomento, formato, livello, linguaggio, cosa includere), oppure (2) quando l'utente ti chiede "
                "di fargli domande (quiz, interrogazione, intervista, scelta guidata): allora OGNI domanda passa "
                "da qui, una per volta, con le risposte possibili in options e mai elencate nel testo. NON usarlo per conferme ovvie o per chiedere se va bene: in quel caso procedi. "
                "L'utente può sempre scrivere una risposta diversa dalle opzioni."),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {"type": "string", "description": "La domanda, breve e chiara"},
                    "options": {"type": "array", "items": {"type": "string"},
                                "description": "Da 2 a 5 risposte possibili, brevi (poche parole ciascuna)"},
                    "multiple": {"type": "boolean", "description": "true se l'utente può sceglierne più di una"},
                },
                "required": ["question", "options"],
            },
        },
    }, "web": {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": (
                "Cerca su internet (DuckDuckGo) e restituisce titolo, indirizzo e breve estratto dei primi "
                "risultati. Usalo per notizie, fatti recenti, versioni di software, prezzi, documentazione, "
                "o quando non sei sicuro di un'informazione che potrebbe essere cambiata. Poi leggi le pagine "
                "utili con fetch_url e cita le fonti con il loro indirizzo."),
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "La ricerca, come la scriveresti su un motore di ricerca"}},
                "required": ["query"],
            },
        },
    }, "web_fetch": {
        "type": "function",
        "function": {
            "name": "fetch_url",
            "description": (
                "Scarica una pagina web e ne restituisce il testo (al massimo ~12000 caratteri). Usalo per "
                "leggere un risultato di web_search o un indirizzo dato dall'utente. Se la pagina è bloccata "
                "o vuota, prova un altro risultato."),
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string", "description": "Indirizzo completo (https://...)"}},
                "required": ["url"],
            },
        },
    }}
    def do_chat(self, msg):
        rid = msg["rid"]
        body = {
            "model": msg.get("model") or self.settings["model"],
            "messages": msg["messages"],
            "stream": True,
            "keep_alive": self._keep_alive(),
            "options": {
                "temperature": float(self.settings.get("temperature", 0.7)),
                "num_ctx": int(self.settings.get("num_ctx", 16384)),
                # tetto per ogni passaggio: se gemma si incastra in un ciclo (anche dentro una chiamata a uno
                # strumento, che il motore non mostra finché non è finita) non scrive per dieci minuti fino a riempire
                # la memoria. ~3 minuti di scrittura bastano per qualunque risposta vera
                "num_predict": self.opt("max_tokens"),
            },
        }
        if "think" in msg:
            body["think"] = bool(msg["think"])
        tools = msg.get("tools") or []
        if tools is True:
            tools = ["python"]
        st = {"resp": None, "stop": False, "rounds": self.opt("tool_rounds")}
        open_file = str(msg.get("open_file") or "")
        if "open_file" in tools and open_file and Path(open_file).is_file():
            # VS Code: il file aperto nell'editor si può leggere tutto (solo quello, solo lettura), anche senza agente
            st["open_file"] = open_file
            body.setdefault("tools", []).append(self.OPEN_FILE_TOOL)
        if "files" in tools:
            # modalità agente: strumenti sui file della cartella di lavoro, e più passaggi a disposizione
            wd = str(msg.get("workdir") or "")
            if wd and Path(wd).is_dir():
                st.update(workdir=wd, auto=dict(msg.get("auto") or {}), rounds=self.opt("agent_rounds"))
                body.setdefault("tools", []).extend(agent_tools.TOOLS.values())
        if tools:
            body.setdefault("tools", []).extend(self.TOOLS[t] for t in tools if t in self.TOOLS)
        if "python" in tools:
            body["tools"].append(self.TRANSLATE_TOOL)
        if "mcp" in tools:
            st["mcp"] = True
            st.setdefault("auto", {}).update(msg.get("auto") or {})
        st["plan_check"] = "plan" in tools
        st["docs"] = [d for d in (msg.get("docs") or []) if isinstance(d, dict) and d.get("id")]
        self.streams[rid] = st
        threading.Thread(target=self._conversation, args=(rid, body), daemon=True).start()

    BAD_CALL_RE = re.compile(r"invalid arguments in call to tool|error parsing tool call|failed to parse tool call", re.I)

    def _rounds(self, rid, body, st, rounds):
        """Il giro modello → strumenti → modello… finché il modello risponde senza strumenti.
        Ritorna (testo dell'ultima risposta, statistiche)."""
        stats, content = {}, ""
        used_tools = nudged = faked = False
        seen = {}
        after_tool = bool(body["messages"]) and body["messages"][-1].get("role") == "tool"   # es. documenti già letti
        bad_calls = recheck = 0
        ran_cmd = edited_after = False
        for _ in range(rounds):
            try:
                content, calls, stats = self._stream_once(rid, body, st)
            except RuntimeError as e:
                # il motore rifiuta una chiamata a uno strumento con JSON rotto (succede con file lunghi scritti
                # in una volta): lo si dice al modello e riprova, invece di far fallire tutto il passo
                if st["stop"] or bad_calls >= 2 or not self.BAD_CALL_RE.search(str(e)):
                    raise
                bad_calls += 1
                body["messages"].append({"role": "user", "content": (
                    "(La tua ultima chiamata a uno strumento non è arrivata: gli argomenti non erano JSON valido "
                    f"[{str(e)[-200:]}]. Riprova. Se stavi scrivendo un file lungo, scrivilo più corto o cambialo un "
                    "pezzo alla volta con edit_file; attenzione alle virgolette e alle barre rovesciate nel testo.)")})
                continue
            if not calls and (used_tools or after_tool) and not content.strip() and not nudged and not st["stop"]:
                # alcuni modelli dopo uno strumento restituiscono una risposta vuota: un solo sollecito
                nudged = True
                body["messages"].append({"role": "user", "content": "(Continua e rispondi alla mia richiesta.)"})
                continue
            if not calls and not st["stop"] and not faked:
                fake = self._fake_image_call(content, body)
                if fake:
                    # il modello ha scritto a parole "[Immagine generata con generate_image ...]" invece di
                    # chiamare lo strumento: la generiamo davvero con il prompt che ha scritto
                    faked = True
                    self._tool_call(rid, fake, st, body)
                    break
            if not calls and not st["stop"] and ran_cmd and edited_after and recheck < 2:
                # agente: ha cambiato i file dopo l'ultima prova e sta per dire che funziona: prima si riprova
                recheck += 1
                edited_after = False
                body["messages"].append({"role": "assistant", "content": content})
                body["messages"].append({"role": "user", "content": (
                    "(Hai modificato dei file dopo l'ultimo comando che hai eseguito. Prima di concludere riesegui gli "
                    "stessi test o comandi con run_command e controlla il risultato; se qualcosa non va, correggi. "
                    "Nella risposta finale riporta il risultato vero dell'ultima esecuzione.)")})
                continue
            if st["stop"] or not calls:
                break
            used_tools = True
            for call in calls:
                name = call.get("function", {}).get("name", "")
                if name == "run_command":
                    ran_cmd, edited_after = True, False
                elif name in ("write_file", "edit_file"):
                    edited_after = True
            body["messages"].append({"role": "assistant", "content": content, "tool_calls": calls})
            for call in calls:
                if st["stop"]:
                    break
                # lo stesso strumento con gli stessi argomenti più volte: il modello gira a vuoto
                sig = json.dumps(call.get("function", {}), sort_keys=True, default=str)
                seen[sig] = seen.get(sig, 0) + 1
                if seen[sig] >= 3:
                    body["messages"].append({"role": "tool", "tool_name": call.get("function", {}).get("name", ""),
                                             "content": "Hai già chiamato questo strumento con gli stessi argomenti e il "
                                             "risultato non cambia. Non richiamarlo: usa quello che sai e concludi, "
                                             "oppure spiega all'utente cosa manca."})
                    continue
                body["messages"].append(self._tool_call(rid, call, st, body))
            if seen and max(seen.values()) >= 5:
                break
        else:
            self.send("delta", rid=rid, content=self.ui("\n\n*(troppi passaggi con gli strumenti: interrotto)*"), thinking="")
        return content, stats

    def _conversation(self, rid, body):
        st = self.streams[rid]
        stats = {}
        try:
            eng = getattr(self, "engine", None)
            if eng and self.settings.get("backend", "ollama") == "ollama" and eng.loaded(body["model"]) is False:
                self.send("wait_note", rid=rid, text=self.ui("Carico il modello in memoria… dopo l'avvio del computer può volerci un minuto."))
                eng.prefetch(body["model"], lambda: st["stop"])
            if st.get("mcp"):
                self._mcp_prepare(body)
            if st.get("docs"):
                self._docs_prepare(rid, body, st)
            if st.get("plan_check") and not st["stop"]:
                self._maybe_plan(rid, body, st)
            if not st.get("final_done"):
                _, stats = self._rounds(rid, body, st, st.get("rounds", self.opt("tool_rounds")))
            self.send("done", rid=rid, stopped=st["stop"], stats=stats)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:500]
            self.send("done", rid=rid, error=f"HTTP {e.code}: {detail}")
        except Exception as e:
            if st["stop"]:
                self.send("done", rid=rid, stopped=True, stats=stats)
            else:
                self.send("done", rid=rid, error=f"{type(e).__name__}: {e}")
        finally:
            self.streams.pop(rid, None)

    FAKE_IMAGE_RE = re.compile(r"\[Immagine generata con generate_image[^«\]]*«(.+?)»(?:, formato (\w+))?", re.S)

    def _fake_image_call(self, content, body):
        if not any(t.get("function", {}).get("name") == "generate_image" for t in body.get("tools", [])):
            return None
        m = self.FAKE_IMAGE_RE.search(content or "")
        if not m or not m.group(1).strip():
            return None
        args = {"prompt": m.group(1).strip()}
        if m.group(2) in ("quadrata", "orizzontale", "verticale"):
            args["format"] = m.group(2)
        return {"function": {"name": "generate_image", "arguments": args}}

    OOM_RE = re.compile(r"out of memory|cudaMalloc failed|runtime OOM|failed to allocate|ErrorOutOfDeviceMemory", re.I)

    @staticmethod
    def _drop_old_images(body):
        """Toglie le immagini da tutti i messaggi tranne la domanda appena fatta: meno memoria per la scheda video.
        Ritorna True se ha tolto qualcosa."""
        msgs = body.get("messages", [])
        old = [m for m in msgs[:-1] if m.get("images")]
        for m in old:
            n = len(m.pop("images"))
            m["content"] = f"[{n} immagine/i allegate qui dall'utente, non più inviate per risparmiare memoria]\n" + (m.get("content") or "")
        return bool(old)

    def _stream_once(self, rid, body, st):
        """Una richiesta, ripetuta una volta se il motore cade senza aver scritto nulla (di solito memoria della
        scheda video esaurita, con chat lunghe e immagini): la seconda volta senza le immagini vecchie."""
        try:
            return self._stream_once_raw(rid, body, st)
        except (urllib.error.HTTPError, RuntimeError) as e:
            text = e.read().decode(errors="replace")[:2000] if isinstance(e, urllib.error.HTTPError) else str(e)
            if st["stop"] or st.get("wrote") or st.get("retried") or not (self.OOM_RE.search(text) or "senza rispondere" in text):
                if self.OOM_RE.search(text):
                    raise RuntimeError(self.ui("La scheda video ha finito la memoria. Compatta la chat (📝 nel menu della chat), "
                                               "apri una chat nuova o scegli un contesto più piccolo nelle Impostazioni.")) from None
                if isinstance(e, urllib.error.HTTPError):
                    raise RuntimeError(f"HTTP {e.code}: {text[:500]}") from None
                raise
            st["retried"] = True
            self._drop_old_images(body)
            self.send("toast", text=self.ui("Il motore ha finito la memoria: riprovo senza le immagini vecchie…"))
            time.sleep(3)                     # Ollama intanto libera e ricarica il modello
            return self._stream_once(rid, body, st)

    def _stream_once_raw(self, rid, body, st):
        """Una richiesta in streaming. Ritorna (testo, tool_calls, statistiche)."""
        stats, calls, full, done = {}, [], [], False
        st["wrote"] = False
        with self.backend.chat(body, timeout=600) as resp:
            st["resp"] = resp
            buf_c, buf_t, last = [], [], 0.0
            for d in resp:
                if st["stop"]:
                    break
                if "error" in d:
                    raise RuntimeError(d["error"])
                m = d.get("message", {})
                if m.get("content"):
                    buf_c.append(m["content"])
                    full.append(m["content"])
                if m.get("thinking"):
                    buf_t.append(m["thinking"])
                if m.get("tool_calls"):
                    calls.extend(m["tool_calls"])
                now = time.monotonic()
                if (buf_c or buf_t) and (now - last > 0.05 or d.get("done")):
                    st["wrote"] = True
                    self.send("delta", rid=rid, content="".join(buf_c), thinking="".join(buf_t))
                    buf_c, buf_t, last = [], [], now
                if d.get("done"):
                    done = True
                    stats = {k: d.get(k) for k in ("eval_count", "eval_duration", "prompt_eval_count")}
                    if d.get("done_reason") == "length":
                        st["cut"] = True
            if buf_c or buf_t:
                st["wrote"] = True
                self.send("delta", rid=rid, content="".join(buf_c), thinking="".join(buf_t))
        st["resp"] = None
        if st.pop("cut", False):
            n = stats.get("eval_count") or "?"
            if not full and not calls:
                raise RuntimeError(self.ui("Il modello ha scritto {n} token senza mostrare nulla: si è incastrato in un ciclo. "
                                           "Riprova (Rigenera) o riformula la domanda.", n=n))
            self.send("toast", text=self.ui("Risposta interrotta: troppo lunga ({n} token).", n=n))
        if not done and not st["stop"]:
            # Ollama a volte chiude la risposta a metà (es. memoria esaurita mentre legge un'immagine) senza dire nulla
            raise RuntimeError(self.ui("Il motore si è interrotto senza rispondere (succede quando la scheda video finisce la memoria)."))
        return "".join(full), calls, stats

    def _tool_call(self, rid, call, st, body=None):
        fn = call.get("function", {})
        name = fn.get("name", "")
        args = fn.get("arguments", {})
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                args = {"code": args}
        if name == "create_plan" and body is not None:
            return self._plan_call(rid, args, st, body)
        if name in ("read_document_pages", "search_document"):
            return self._doc_tool(rid, name, args, st, body)
        if name == "translate_document":
            return self._translate_call(rid, args, st, body or {})
        if name == "save_memory":
            fact = str(args.get("fact", "")).strip()
            self.send("tool_start", rid=rid, tool="memory", code=fact)
            if fact:
                self.add_memory(fact)
            self.send("tool_end", rid=rid, code=0 if fact else 1)
            return {"role": "tool", "tool_name": name, "content": ("Ricordo salvato. Ora continua: rispondi al resto della richiesta dell'utente, se c'è; altrimenti conferma in una frase." if fact else "Fatto vuoto.")}
        if name == "search_notes":
            return self._notes_call(rid, args.get("query", ""))
        if name == "generate_image":
            return self._image_call(rid, args)
        if name == "ask_user":
            return self._ask_call(rid, args, st)
        if name in ("web_search", "fetch_url"):
            return self._web_call(rid, name, args)
        if name == "read_open_file":
            return self._open_file_call(rid, args, st)
        if name in agent_tools.NAMES:
            return self._agent_call(rid, name, args, st)
        if name != "run_python" and name in self.mcp.tools:
            return self._mcp_call(rid, name, args, st)
        if name != "run_python":
            return {"role": "tool", "tool_name": name, "content": f"Strumento sconosciuto: {name}"}
        code = args.get("code", "")
        self.send("tool_start", rid=rid, code=code)
        out = []

        def on_line(stream, text):
            out.append(text)
            self.send("tool_out", rid=rid, stream=stream, text=text)
        rc, images = self.exec_code("python", code, on_line, key=rid, sandbox=True,
                                    timeout=min(60.0, float(self.opt("run_timeout"))))
        self.send("tool_end", rid=rid, code=rc, images=images)
        text = "".join(out)
        if len(text) > 6000:
            text = text[:2500] + "\n...[output troncato]...\n" + text[-3000:]
        result = f"exit code {rc}\n{text or '(nessun output: usa print())'}"
        pics = [i for i in images if "src" in i]
        files = [i for i in images if "file" in i]
        if pics:
            result += f"\n[{len(pics)} figura/e mostrata/e all'utente]"
        if files:
            result += ("\n[File creati, che l'utente vede da solo con i pulsanti Apri e Salva (non scrivere link): " +
                       ", ".join(f'{i["name"]} (percorso, leggibile da run_python: {i["file"]})' for i in files) + "]")
        return {"role": "tool", "tool_name": name, "content": result}

    # ---------- 📋 compiti impegnativi: piano + un assistente nuovo per ogni passo ----------
    WORKER_NOTE = """

---
SEI UN ASSISTENTE CHE SVOLGE UN SOLO PASSO di un compito più grande, pianificato da un altro assistente.
Non vedi la chat con l'utente: hai solo quello che c'è nel messaggio qui sotto. Svolgi il tuo passo per intero,
usando gli strumenti quando servono (calcoli, file, ricerche). Non fare domande se non è indispensabile.
Alla fine scrivi il RISULTATO COMPLETO del passo: è l'unica cosa che passa ai passi successivi e a chi scrive la
risposta finale, quindi metti dentro tutto ciò che serve (dati, numeri, codice, file creati, conclusioni, fonti),
in modo ordinato, senza saluti né commenti sul procedimento.
I file creati dai passi precedenti (immagini, documenti) sono elencati con il loro percorso: run_python li può leggere,
per esempio per inserire le immagini in una presentazione o completare un documento. Mai segnaposto come
"[inserire qui l'immagine]": se un'immagine serve e c'è, inseriscila; se non c'è, disegna uno schema con matplotlib."""

    PLAN_SCHEMA = {"type": "object", "required": ["goal", "tipo", "steps"], "properties": {
        "goal": {"type": "string"},
        "tipo": {"type": "string", "enum": ["lavoro", "documento"]},
        "steps": {"type": "array", "minItems": 2, "maxItems": 12, "items": {
            "type": "object", "required": ["title", "brief", "sezione"],
            "properties": {"title": {"type": "string"}, "brief": {"type": "string"}, "sezione": {"type": "boolean"}}}}}}

    DOC_WORKER_NOTE = """
IL TUO PASSO SCRIVE UNA SEZIONE DI UN DOCUMENTO: il tuo risultato verrà incollato così com'è nel testo finale.
Inizia con il titolo della sezione come "## Titolo" e scrivi solo la sezione, completa e curata, senza premesse,
commenti sul lavoro o saluti. Resta coerente con le sezioni già scritte (stessi termini, simboli, dati, tono) e non
ripetere ciò che dicono già: semmai richiamalo in una frase."""

    DOC_LINE_RE = re.compile(r"\n*📄 \*\*[^\n]*\*\* — (?:documento grande \(\d+ pagine\): letto a parti|"
                             r"large document \(\d+ pages\): read in parts)")

    def _maybe_plan(self, rid, body, st):
        """Prima di rispondere: è un compito impegnativo? Se sì, il piano si fa subito e in modo affidabile
        (i modelli piccoli spesso rispondono di getto invece di chiamare create_plan da soli)."""
        msgs = body.get("messages", [])
        last = next((m for m in reversed(msgs) if m.get("role") == "user"), None)
        if not last or (msgs[-1] is not last and not st.get("docs_read")):
            return
        text = self.DOC_LINE_RE.sub("", str(last.get("content", ""))).strip()
        if len(text) < 90:            # le richieste brevi non sono mai "compiti"
            return
        model = body["model"]
        prev = "\n".join(f"{m['role']}: {str(m.get('content', ''))[:600]}" for m in msgs[-4:-1]
                         if m.get("role") in ("user", "assistant") and m.get("content"))
        try:
            verdict = self._llm_once(model, [{"role": "user", "content":
                "Decidi se questa richiesta è un COMPITO IMPEGNATIVO da dividere in passi svolti separatamente. "
                "Sì solo se richiede più fasi di lavoro sostanziali: produrre più sezioni o parti, più calcoli o analisi "
                "distinte, codice con più componenti, ricerca e poi sintesi, un confronto ampio. "
                "No per domande, spiegazioni, una singola operazione o modifica, conversazione, richieste brevi." +
                (" Ci sono documenti allegati già letti e consultabili: rispondere a domande su di essi, anche con "
                 "confronti e numeri, NON è impegnativo; lo è solo se chiede di produrre un testo lungo (report, "
                 "relazione, rassegna) o elaborazioni in più fasi (calcoli, codice)." if st.get("doc_objs") else "") + "\n\n" +
                (f"Contesto recente:\n{prev}\n\n" if prev else "") + f"Richiesta:\n{text[:4000]}"}], st,
                {"type": "object", "required": ["impegnativo"], "properties": {"impegnativo": {"type": "boolean"}}})
            if not json.loads(verdict or "{}").get("impegnativo"):
                return
            tools = ", ".join(t["function"]["name"] for t in body.get("tools", [])
                              if t["function"]["name"] not in ("create_plan", "save_memory")) or "nessuno"
            plan = json.loads(self._llm_once(model, [{"role": "system", "content": msgs[0].get("content", "") if msgs and msgs[0].get("role") == "system" else ""},
                *[m for m in msgs[1:] if m.get("role") in ("user", "assistant") and m.get("content")][-6:],
                {"role": "user", "content":
                 f"Prima di svolgerlo, scrivi il PIANO di questo compito: 2-{self.opt('plan_steps')} passi in ordine (fino a {max(12, self.opt('plan_steps'))} per un documento). "
                 "tipo = 'documento' se l'utente chiede un TESTO LUNGO da consegnare (report, relazione, tesina, articolo, "
                 "capitolo, manuale, documentazione): allora ogni passo con sezione=true scrive UNA sezione del testo finale, "
                 "nell'ordine in cui comparirà, e il suo brief dice cosa deve contenere e quanto deve essere lungo; eventuali "
                 "passi preparatori (ricerche, calcoli, dati) hanno sezione=false e vanno prima. Il testo verrà poi "
                 "controllato da un revisore e montato in automatico. Altrimenti tipo = 'lavoro' e sezione=false. "
                 "Ogni passo sarà svolto da un "
                 "assistente nuovo che vedrà SOLO l'obiettivo, il suo brief e i risultati dei passi precedenti, con questi "
                 f"strumenti: {tools}. Quindi ogni brief deve essere dettagliato e autosufficiente: cosa fare, dati e "
                 "vincoli dell'utente da rispettare (riportali per intero), file o fonti da usare, che forma deve avere il "
                 "risultato. Non mettere un passo finale di sola 'sintesi': la risposta finale la scrivi tu dopo. "
                 "goal = l'obiettivo completo con tutti i requisiti dell'utente." +
                 self._answer_lang(next((str(m.get("content", "")) for m in reversed(msgs) if m.get("role") == "user"), "")) +
                 (f"\n\nMATERIALE GIÀ RACCOLTO DAI DOCUMENTI ALLEGATI (lo riceverà anche ogni passo, non serve rileggerli):\n"
                  f"{st['plan_context'][:int(int(body['options'].get('num_ctx', 16384)) * 3.2 * 0.3)]}" if st.get("plan_context") else "")}],
                 st, self.PLAN_SCHEMA))
        except Exception:
            return
        if st["stop"] or len(plan.get("steps") or []) < 2:
            return
        call = {"function": {"name": "create_plan", "arguments": plan}}
        body["messages"].append({"role": "assistant", "content": "", "tool_calls": [call]})
        body["messages"].append(self._plan_call(rid, plan, st, body))
        if st.get("doc_written"):
            st["final_done"] = True     # il documento è già stato mostrato: niente risposta da riscrivere
        # niente secondo piano: ora gemma scrive la risposta finale con i risultati
        body["tools"] = [t for t in body.get("tools", []) if t["function"]["name"] != "create_plan"] or None
        if not body["tools"]:
            body.pop("tools")

    def _plan_call(self, rid, args, st, body):
        goal = str(args.get("goal", "")).strip()
        steps = args.get("steps") or []
        if isinstance(steps, str):
            try:
                steps = json.loads(steps)
            except ValueError:
                steps = [{"title": s.strip(), "brief": s.strip()} for s in steps.split("\n") if s.strip()]
        is_doc = str(args.get("tipo", "")).strip().lower() == "documento"
        steps = [{"title": str(s.get("title") or self.ui("Passo {n}", n=i + 1)).strip(), "brief": str(s.get("brief") or s.get("title") or "").strip(),
                  "sezione": bool(s.get("sezione", True)) if is_doc else False}
                 for i, s in enumerate(steps) if isinstance(s, dict)][:max(12, self.opt("plan_steps")) if is_doc else self.opt("plan_steps")]
        is_doc = is_doc and sum(s["sezione"] for s in steps) >= 2
        if len(steps) < 2:
            return {"role": "tool", "tool_name": "create_plan",
                    "content": "Il piano deve avere almeno 2 passi: se il compito è semplice, rispondi direttamente."}
        shown = [{"title": s["title"], "brief": s["brief"]} for s in steps]
        if is_doc:
            shown += [{"title": self.ui("Controllo di coerenza"), "brief": self.ui(
                           "Un revisore legge tutto il documento e cerca contraddizioni, ripetizioni, termini o notazioni diversi, "
                           "salti tra le sezioni e richieste dell'obiettivo mancanti.")},
                      {"title": self.ui("Correzioni e montaggio"), "brief": self.ui(
                          "Le sezioni con problemi vengono riscritte cambiando solo il necessario; poi le sezioni vengono unite "
                          "nel documento finale.")}]
        self.send("tool_start", rid=rid, tool="plan", code=goal, plan=shown, title=self.ui("Documento") if is_doc else None,
                  plan_kind="document" if is_doc else None)
        # gli assistenti dei passi hanno gli stessi strumenti, tranne il piano (niente piani dentro i piani)
        wtools = [t for t in body.get("tools", []) if t.get("function", {}).get("name") != "create_plan"]
        system = next((m["content"] for m in body["messages"] if m.get("role") == "system"), "")
        ctx = int(body.get("options", {}).get("num_ctx", 16384))
        material = st.get("plan_context") or ""
        if material:
            material = material[:int(ctx * 3.2 * 0.3)]
        prev_budget = int(ctx * 3.2 * (0.25 if material else 0.35))   # caratteri dei risultati precedenti per passo
        # le richieste dell'utente con le sue parole: l'obiettivo è un riassunto del modello e perde i dettagli
        # (nomi di funzioni, formati, casi particolari) che i passi devono rispettare
        asks, room = [], int(ctx * 3.2 * 0.15)
        for m in reversed(body.get("messages", [])):
            if m.get("role") == "user" and isinstance(m.get("content"), str) and m["content"].strip() and room > 200:
                asks.insert(0, m["content"].strip()[:room])
                room -= len(asks[0])
        asks_txt = "\n\n---\n\n".join(asks)
        results = []
        for i, step in enumerate(steps):
            if st["stop"]:
                break
            self.send("plan_progress", rid=rid, index=i, status="running")
            done_txt = ""
            if results:
                per = max(800, prev_budget // len(results))
                done_txt = "\n\n".join(f"### Passo {n + 1}: {steps[n]['title']}\n" +
                                        (r if len(r) <= per else r[:per * 2 // 3] + "\n[…]\n" + r[-per // 3:])
                                        for n, r in enumerate(results))
            outline = "\n".join(f"{n + 1}. {s['title']}" + ("   ← IL TUO PASSO" if n == i else "") for n, s in enumerate(steps))
            user = ((f"RICHIESTA DELL'UTENTE (parole esatte: rispetta nomi, formati e requisiti):\n{asks_txt}\n\n" if asks_txt else "") +
                    f"OBIETTIVO GENERALE:\n{goal}\n\nPIANO COMPLETO:\n{outline}\n\n" +
                    (f"MATERIALE DAI DOCUMENTI ALLEGATI (schede e appunti di lettura; per i dettagli usa search_document e "
                     f"read_document_pages):\n{material}\n\n" if material else "") +
                    (f"RISULTATI DEI PASSI PRECEDENTI:\n{done_txt}\n\n" if done_txt else "") +
                    f"IL TUO PASSO ({i + 1} di {len(steps)}): {step['title']}\n{step['brief']}")
            wbody = dict(body)
            note = self.WORKER_NOTE + (self.DOC_WORKER_NOTE if is_doc and step["sezione"] else "")
            wbody["messages"] = self._lang([{"role": "system", "content": system + note + self._answer_lang(goal)},
                                            {"role": "user", "content": user}])
            if wtools:
                wbody["tools"] = wtools
            else:
                wbody.pop("tools", None)
            sub = f"{rid}:w{i}"
            self.streams[sub] = st      # stesso stato: ■ ferma anche i passi, le conferme funzionano uguale
            t0 = time.time()
            try:
                text, _ = self._rounds(sub, wbody, st, st.get("rounds", self.opt("tool_rounds")))
                if not text.strip():
                    # risultato = l'ultima cosa scritta (se ha finito con uno strumento)
                    text = next((m.get("content", "") for m in reversed(wbody["messages"])
                                 if m.get("role") == "assistant" and m.get("content", "").strip()), "")
                err = None
            except Exception as e:
                text, err = "", f"{type(e).__name__}: {e}"
            finally:
                self.streams.pop(sub, None)
            text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
            made = made_files(wbody["messages"])
            if text and made:
                text += ("\n\nFILE PRODOTTI IN QUESTO PASSO (i passi successivi li leggono da questi percorsi, "
                         "per esempio per inserire le immagini o unire i documenti):\n" + "\n".join(f"- {f}" for f in made))
            results.append(text or f"(passo non riuscito{': ' + err if err else ''})")
            self.send("plan_progress", rid=rid, index=i, status="error" if err or not text else ("stopped" if st["stop"] else "done"),
                      error=err, secs=round(time.time() - t0))
        stopped = st["stop"] or len(results) < len(steps)
        if is_doc and not stopped:
            document, n_fix = self._doc_review(rid, goal, steps, results, st, body)
            self.send("tool_end", rid=rid, code=1 if st["stop"] else 0)
            if st["stop"]:
                return {"role": "tool", "tool_name": "create_plan", "content": "Il compito è stato interrotto dall'utente."}
            self.send("delta", rid=rid, content=document, thinking="")
            st["doc_written"] = True
            return {"role": "tool", "tool_name": "create_plan", "content":
                    f"Il documento finale ({len(document.split())} parole, {sum(s['sezione'] for s in steps)} sezioni, "
                    f"{n_fix} correzioni di coerenza) è già stato mostrato all'utente per intero sotto il piano. NON riscriverlo "
                    "e non riassumerlo: aggiungi al massimo una o due frasi finali, oppure niente."}
        budget = int(ctx * 3.2 * 0.5)
        per = max(1200, budget // max(1, len(results)))
        report = "\n\n".join(f"### Passo {n + 1}: {steps[n]['title']}\n" +
                               (r if len(r) <= per else r[:per * 2 // 3] + "\n[…]\n" + r[-per // 3:])
                               for n, r in enumerate(results))
        self.send("tool_end", rid=rid, code=1 if stopped else 0)
        tail = ("Il compito è stato interrotto dall'utente." if stopped else
                "Tutti i passi sono finiti. Ora scrivi all'utente la RISPOSTA FINALE: integra i risultati in un unico testo "
                "completo e ordinato (con i dati, il codice e le conclusioni che servono, non solo un elenco di cosa è "
                "stato fatto). L'utente vede i passi sopra la tua risposta: non ripeterli uno per uno e non parlare del piano.")
        return {"role": "tool", "tool_name": "create_plan", "content": f"RISULTATI DEI PASSI:\n\n{report}\n\n{tail}"}

    # ---------- 📝 documenti lunghi: revisione della coerenza e montaggio ----------
    REVIEW_PROMPT = """Sei il revisore finale di un documento scritto a più mani: ogni sezione l'ha scritta un assistente
diverso, che vedeva solo un riassunto delle sezioni precedenti. Il tuo compito è trovare i problemi di COERENZA DELL'INSIEME.

OBIETTIVO E REQUISITI DELL'UTENTE:
{goal}

DOCUMENTO ({n} sezioni{cut}):
{doc}

Cerca solo problemi concreti e importanti:
- contraddizioni tra sezioni (numeri, dati, date, definizioni, conclusioni);
- ripetizioni: la stessa cosa spiegata in più sezioni;
- termini, simboli, notazione, unità di misura o nomi usati in modo diverso;
- tono, registro o persona (io / noi / impersonale) diversi; livelli dei titoli incoerenti;
- requisiti dell'utente non rispettati o parti mancanti;
- riferimenti a sezioni, figure, tabelle o risultati che non esistono;
- passaggi bruschi tra una sezione e la successiva.
Per ogni problema indica il numero della sezione da correggere (1-{n}), il problema e la correzione precisa (cosa
scrivere, cambiare o togliere). Non segnalare gusti personali. Se il documento è coerente lascia la lista vuota.
titolo = un buon titolo per il documento."""

    REVISE_PROMPT = """Sei l'editor finale di un documento scritto a più mani.

OBIETTIVO DEL DOCUMENTO:
{goal}

INDICE:
{outline}
{around}
PROBLEMI DA CORREGGERE IN QUESTA SEZIONE (segnalati dal revisore):
{issues}

SEZIONE DA CORREGGERE:
{section}

Riscrivi la sezione per intero applicando le correzioni e cambiando il meno possibile: mantieni contenuto, dati,
formule, codice, lunghezza e titolo. Restituisci SOLO la sezione corretta, senza commenti prima o dopo."""

    @staticmethod
    def _as_section(text, title):
        text = (text or "").strip()
        text = re.sub(r"^#\s+", "## ", text)            # un "# Titolo" di sezione diventa "## Titolo"
        if not text.startswith("#"):
            text = f"## {title}\n\n{text}"
        return text

    def _doc_review(self, rid, goal, steps, results, st, body):
        """Controllo di coerenza di tutte le sezioni, correzione di quelle con problemi, montaggio.
        Ritorna (documento in markdown, numero di sezioni corrette)."""
        ctx = int(body.get("options", {}).get("num_ctx", 16384))
        model = body["model"]
        idx = [i for i, s in enumerate(steps) if s["sezione"]]
        sections = [self._as_section(results[i], steps[i]["title"]) for i in idx]
        titles = [steps[i]["title"] for i in idx]
        ri, ci = len(steps), len(steps) + 1
        # 1) revisione
        self.send("plan_progress", rid=rid, index=ri, status="running")
        t0 = time.time()
        budget = int(ctx * 3.2 * 0.6)
        cut = sum(len(x) for x in sections) > budget
        per = budget // max(1, len(sections))
        shown = [x if not cut or len(x) <= per else x[:per * 2 // 3] + "\n[…parte centrale omessa…]\n" + x[-per // 3:]
                 for x in sections]
        doc_txt = "\n\n".join(f"=== SEZIONE {k + 1} ===\n{x}" for k, x in enumerate(shown))
        schema = {"type": "object", "required": ["titolo", "problemi"], "properties": {
            "titolo": {"type": "string"},
            "problemi": {"type": "array", "maxItems": 12, "items": {"type": "object",
                         "required": ["sezione", "problema", "correzione"], "properties": {
                             "sezione": {"type": "integer"}, "problema": {"type": "string"}, "correzione": {"type": "string"}}}}}}
        err, rev = None, {}
        try:
            rev = json.loads(self._llm_once(model, [{"role": "user", "content": self.REVIEW_PROMPT.format(
                goal=goal, n=len(sections), cut=", alcune accorciate nel mezzo per spazio" if cut else "", doc=doc_txt)}],
                st, schema) or "{}")
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
        issues = {}
        for p in rev.get("problemi") or []:
            try:
                k = int(p.get("sezione")) - 1
            except (TypeError, ValueError):
                continue
            if 0 <= k < len(sections) and str(p.get("correzione", "")).strip():
                issues.setdefault(k, []).append(p)
        sub = f"{rid}:w{ri}"
        if err:
            report = self.ui("Revisione non riuscita ({err}): il documento resta com'è.", err=err)
        elif not issues:
            report = self.ui("Nessun problema di coerenza trovato.")
        else:
            report = self.ui("Trovati {n} problemi in {s} sezioni:", n=sum(len(v) for v in issues.values()), s=len(issues)) + "\n\n" + "\n".join(
                f"- **{k + 1}. {titles[k]}**: {p['problema'].strip()} → *{p['correzione'].strip()}*"
                for k in sorted(issues) for p in issues[k])
        self.send("delta", rid=sub, content=report, thinking="")
        self.send("plan_progress", rid=rid, index=ri, status="stopped" if st["stop"] else ("error" if err else "done"),
                  error=err, secs=round(time.time() - t0))
        # 2) correzioni, una sezione alla volta
        self.send("plan_progress", rid=rid, index=ci, status="running")
        t0 = time.time()
        sub = f"{rid}:w{ci}"
        outline = "\n".join(f"{k + 1}. {t}" for k, t in enumerate(titles))
        fixed = 0
        for k in sorted(issues):
            if st["stop"]:
                break
            self.send("delta", rid=sub, content=f"- {k + 1}. {titles[k]}: " + self.ui("correggo…"), thinking="")
            around = ""
            if k > 0:
                around += f"\nFINE DELLA SEZIONE PRECEDENTE:\n…{sections[k - 1][-1200:]}\n"
            if k + 1 < len(sections):
                around += f"\nINIZIO DELLA SEZIONE SUCCESSIVA:\n{sections[k + 1][:1200]}…\n"
            try:
                new = self._llm_once(model, [{"role": "user", "content": self.REVISE_PROMPT.format(
                    goal=goal, outline=outline, around=around, section=sections[k],
                    issues="\n".join(f"- {p['problema'].strip()} → {p['correzione'].strip()}" for p in issues[k]))}], st)
                new = re.sub(r"<think>.*?</think>", "", new or "", flags=re.S).strip()
                new = re.sub(r"^```(?:markdown|md)?\n(.*)\n```$", r"\1", new, flags=re.S).strip()
            except Exception as e:
                new = ""
                self.send("delta", rid=sub, content=self.ui(" non riuscita ({e})", e=type(e).__name__) + "\n", thinking="")
                continue
            if len(new) >= len(sections[k]) * 0.6:
                sections[k] = self._as_section(new, titles[k])
                fixed += 1
                self.send("delta", rid=sub, content=" ✓\n", thinking="")
            else:
                self.send("delta", rid=sub, content=self.ui(" lasciata com'era (la correzione era incompleta)") + "\n", thinking="")
        if not issues:
            self.send("delta", rid=sub, content=self.ui("Niente da correggere."), thinking="")
        title = str(rev.get("titolo") or "").strip().lstrip("# ") or goal.split("\n")[0][:90]
        document = f"# {title}\n\n" + "\n\n".join(sections)
        self.send("delta", rid=sub, content="\n\n" + self.ui("Documento montato: {s} sezioni, {w} parole.", s=len(sections), w=len(document.split())), thinking="")
        self.send("plan_progress", rid=rid, index=ci, status="stopped" if st["stop"] else "done", secs=round(time.time() - t0))
        return document, fixed

    # ---------- 📄 documenti grandi: letti a parti, poi consultati per pagina ----------
    DOC_TOOLS = [
        {"type": "function", "function": {
            "name": "search_document",
            "description": ("Cerca parole in un documento grande allegato alla chat e restituisce le pagine più pertinenti "
                            "con un estratto. Usalo per trovare dove il documento parla di qualcosa, poi leggi quelle "
                            "pagine con read_document_pages."),
            "parameters": {"type": "object", "properties": {
                "query": {"type": "string", "description": "Parole chiave precise (termini, nomi, simboli), non frasi"},
                "document": {"type": "string", "description": "Nome del documento, se ce n'è più di uno"}},
                "required": ["query"]}}},
        {"type": "function", "function": {
            "name": "read_document_pages",
            "description": ("Legge il testo completo di alcune pagine di un documento grande allegato alla chat. Usalo "
                            "per verificare un dettaglio, citare con precisione o approfondire una parte della mappa."),
            "parameters": {"type": "object", "properties": {
                "pages": {"type": "string", "description": "Pagine da leggere, es. '12-15' o '3,7-9' (poche alla volta)"},
                "document": {"type": "string", "description": "Nome del documento, se ce n'è più di uno"}},
                "required": ["pages"]}}}]

    DOC_READ_PROMPT = """TESTO DEL DOCUMENTO «{name}», PAGINE {a}-{b} (di {total}):

{text}

---
Stai leggendo il documento «{name}» una parte alla volta: questa è la parte {i} di {n} (pagine {a}-{b}). Le parti
le leggono assistenti diversi e chi risponderà all'utente vedrà solo gli appunti di tutti, non il testo.

RICHIESTA DELL'UTENTE:
{question}

Scrivi esattamente queste due sezioni:

## Contenuto
Riassunto denso di queste pagine (100-200 parole): argomenti, definizioni, risultati, dati, tabelle e figure
importanti, ognuno con la pagina tra parentesi, es. (pag. 12). Servirà come mappa del documento.

## Per la richiesta
Tutto ciò che in queste pagine serve per la richiesta, completo e preciso: fatti, numeri, formule, passaggi,
brevi citazioni testuali tra virgolette, sempre con (pag. N). Non rispondere tu alla richiesta: raccogli il
materiale per chi risponderà. Se qui non c'è niente di utile scrivi solo: Niente di pertinente."""

    def _docs_prepare(self, rid, body, st):
        """Documenti grandi nella chat: quelli appena allegati si leggono (a parti, o uno per assistente se sono più
        d'uno) con la domanda dell'utente; di tutti, la mappa o la scheda va nel prompt di sistema e gemma ha gli
        strumenti per cercare e rileggere le pagine."""
        seen = set()                     # lo stesso documento allegato due volte conta una volta sola
        uniq = [d for d in st["docs"] if d.get("id") not in seen and not seen.add(d.get("id"))]
        loaded = [(d, doc) for d in uniq for doc in [self.docs.load(d["id"])] if doc]
        st["doc_objs"] = [doc for _, doc in loaded]
        if not loaded:
            return
        msgs = body["messages"]
        last = next((m for m in reversed(msgs) if m.get("role") == "user"), None)
        question = self.DOC_LINE_RE.sub("", str(last.get("content", ""))).strip() if last else ""
        fresh = [doc for d, doc in loaded if d.get("fresh")] if last is not None else []
        ctx = int(body.get("options", {}).get("num_ctx", 16384))
        material = []
        if len(fresh) >= 2:
            report = self._papers_read(rid, fresh, question, st, body)
            call = {"function": {"name": "read_documents", "arguments": {"documents": [d["name"] for d in fresh]}}}
            msgs.append({"role": "assistant", "content": "", "tool_calls": [call]})
            msgs.append({"role": "tool", "tool_name": "read_documents", "content": report})
            material.append(report)
        elif fresh and not st["stop"]:
            doc = fresh[0]
            report = self._doc_read(rid, doc, question, st, body)
            call = {"function": {"name": "read_document", "arguments": {"document": doc["name"]}}}
            msgs.append({"role": "assistant", "content": "", "tool_calls": [call]})
            msgs.append({"role": "tool", "tool_name": "read_document", "content": report})
            material.append(report)
        if fresh:
            st["docs_read"] = True
            for doc in fresh:
                doc.update(self.docs.load(doc["id"]) or {})      # mappa e scheda appena scritte
        if material:
            st["plan_context"] = "\n\n".join(material)
        # mappa (o scheda) di ogni documento nel prompt di sistema
        budget = int(ctx * 3.2 * 0.15)
        per_doc = max(600, budget // len(loaded))
        blocks = []
        for _, doc in loaded:
            head = f"### «{doc['name']}» — {len(doc['pages'])} pagine"
            if doc.get("card"):
                card = re.split(r"\n#+\s*" + self._head_re("Per la richiesta"), doc["card"])[0].strip()
                card = re.sub(r"\n{2,}", "\n", card)
                blocks.append(f"{head}\n{card if len(card) <= per_doc else card[:per_doc] + '…'}")
                continue
            lines = [head]
            parts = doc.get("map") or []
            per = max(150, per_doc // max(1, len(parts)))
            for p in parts:
                s = re.sub(r"\s+", " ", p.get("summary", "")).strip()
                lines.append(f"- pag. {p['from']}-{p['to']}: {s if len(s) <= per else s[:per] + '…'}")
            if not parts:
                lines.append("- (mappa non ancora pronta: usa search_document per orientarti)")
            blocks.append("\n".join(lines))
        many = len(loaded) > 1
        note = ("\n\nDOCUMENTI ALLEGATI A QUESTA CHAT, troppo grandi per stare interi nella tua memoria: qui c'è " +
                ("la scheda o la mappa di ognuno" if many else "la mappa (cosa c'è in ogni gruppo di pagine)") +
                ". Per i dettagli usa search_document (" + ("senza document cerca in tutti" if many else "ricerca per parole") +
                ") e read_document_pages, e cita il documento e le pagine (pag. N). Quando la domanda riguarda più "
                "documenti, confrontali esplicitamente. Schede e mappe sono riassunti e non contengono tutto: prima di "
                "dire che qualcosa NON c'è o che compare in un solo documento, verificalo con search_document. "
                "Controlla anche le PREMESSE della domanda: se dà per scontato qualcosa che i documenti non dicono o "
                "contraddicono (un metodo, un tipo di dati, un risultato attribuito al documento sbagliato), dillo subito "
                "e correggilo prima di rispondere, invece di ragionare su una premessa falsa. Le pagine da citare sono "
                "quelle del PDF indicate negli estratti (pag. N), non i numeri stampati sulla pagina. Abbrevia «pagina» nella "
                "lingua della risposta (in inglese «p. N»)." + self._answer_lang(question) + "\n\n" +
                "\n\n".join(blocks))
        if msgs and msgs[0].get("role") == "system":
            msgs[0] = {**msgs[0], "content": msgs[0].get("content", "") + note}
        else:
            msgs.insert(0, {"role": "system", "content": note.strip()})
        names = {t["function"]["name"] for t in body.get("tools", [])}
        body.setdefault("tools", []).extend(t for t in self.DOC_TOOLS if t["function"]["name"] not in names)
        if not fresh and question and last is not None and msgs[-1] is last and not st["stop"]:
            self._doc_autosearch(rid, body, st, question, [doc for _, doc in loaded])

    def _doc_autosearch(self, rid, body, st, question, docs_):
        """Domanda su documenti già letti: prima di rispondere si cerca davvero nel testo (i modelli piccoli spesso
        si fidano delle schede e non usano search_document). gemma sceglie le parole, la ricerca è per pagina."""
        about = "\n".join(f"- «{d['name']}»: " + re.sub(r"\s+", " ", (d.get("card") or "".join(p.get("summary", "") for p in d.get("map") or [])
                                                                    or d["pages"][0])[:300]) for d in docs_)
        try:
            qs = json.loads(self._llm_once(body["model"], [{"role": "user", "content":
                "Devi cercare nel testo di questi documenti il materiale per rispondere alla domanda.\n\nDOCUMENTI:\n" + about +
                f"\n\nDOMANDA:\n{question[:2000]}\n\nScrivi 2-6 ricerche brevi di parole chiave (termini tecnici, nomi, sigle, "
                "nomi propri probabili), nella LINGUA DEI DOCUMENTI (se sono in inglese, in inglese). Una ricerca = 1-3 parole."}],
                st, {"type": "object", "required": ["ricerche"], "properties": {"ricerche": {
                    "type": "array", "minItems": 1, "maxItems": 6, "items": {"type": "string"}}}}) or "{}").get("ricerche") or []
        except Exception:
            return
        qs = [q.strip() for q in qs if str(q).strip()][:6]
        if not qs or st["stop"]:
            return
        self.send("tool_start", rid=rid, tool="doc", fn="search_document", code=" · ".join(qs),
                  doc=self.ui("tutti i documenti") if len(docs_) > 1 else docs_[0]["name"])
        best = {}
        for q in qs:
            for d in docs_:
                for r in docmod.search(d, q, k=3, width=700):
                    key = (d["name"], r["page"])
                    b = best.setdefault(key, {"doc": d["name"], "page": r["page"], "score": 0, "snippet": r["snippet"], "q": []})
                    b["score"] += r["score"]
                    b["q"].append(q)
        hits = sorted(best.values(), key=lambda r: -r["score"])
        # almeno un risultato per ogni ricerca, poi i migliori in assoluto
        picked = []
        for q in qs:
            h = next((r for r in hits if q in r["q"] and r not in picked), None)
            if h:
                picked.append(h)
        picked += [r for r in hits if r not in picked][:max(0, 10 - len(picked))]
        text = ("\n\n".join(f"[«{r['doc']}», pag. {r['page']}] (ricerca: {', '.join(r['q'])})\n…{r['snippet']}…" for r in picked)
                if picked else "Nessuna pagina trovata.")
        # dove compare ogni nome specifico (dataset, hardware, metodi...): risponde a "in quali documenti?" senza indovinare
        presence = []
        per_doc = {d["name"]: docmod.names(d, 150) for d in docs_}
        seen = docmod.shared_names(docs_) if len(docs_) > 1 else {}
        label = {d["name"]: self._short_cite(d.get("card", ""), d["name"])[:40]
                 for d in docs_}
        generic = docmod.GENERIC
        shared = [w for w in seen if w not in generic]
        names_txt = ("NOMI PROPRI E SIGLE PIÙ FREQUENTI IN OGNI DOCUMENTO:\n" +
                     "\n".join(f"- «{nm}»: {', '.join([w for w in ws if w not in generic][:60])}" for nm, ws in per_doc.items()) +
                     (f"\nNOMI CHE COMPAIONO IN PIÙ DOCUMENTI: {', '.join(shared[:80])}" if shared else ""))
        if not st["stop"]:
            try:
                terms = json.loads(self._llm_once(body["model"], [{"role": "user", "content":
                    f"DOMANDA:\n{question[:2000]}\n\nDOCUMENTI:\n{about}\n\n{names_txt}\n\nESTRATTI TROVATI:\n{text[:5000]}\n\n"
                    "Elenca fino a 12 NOMI SPECIFICI utili per rispondere (dataset, hardware, sensori, modelli, metodi, sigle, "
                    "nomi propri), di 1-2 parole, scritti come compaiono nel testo: scegli soprattutto dagli elenchi di nomi "
                    "qui sopra. Niente parole generiche (dataset, sensor, hardware). Verranno cercati in tutti i documenti "
                    "per sapere dove compaiono."}], st,
                    {"type": "object", "required": ["nomi"], "properties": {"nomi": {
                        "type": "array", "maxItems": 10, "items": {"type": "string"}}}}) or "{}").get("nomi") or []
            except Exception:
                terms = []
            terms = [str(x).strip() for x in terms if 2 <= len(str(x).strip()) <= 60]
            terms += [re.sub(r"[\d-]+$", "", t) for t in terms if re.search(r"[A-Za-z]{3}[\d-]+$", t)]   # DAVIS346 → anche DAVIS
            for t in dict.fromkeys(terms):
                pat = re.compile(r"(?<!\w)" + re.escape(docmod._norm(t)) + r"(?!\w)")
                where = []
                for d in docs_:
                    pg = [n for n, p in enumerate(d["pages"], 1) if pat.search(docmod._norm(p))]
                    if pg:
                        where.append(self.ui("«{name}» pag. {pages} ({n} pagine)" if len(pg) > 1 else "«{name}» pag. {pages} (1 pagina)",
                                             name=d["name"], pages=", ".join(map(str, pg[:8])) + ("…" if len(pg) > 8 else ""), n=len(pg)))
                presence.append(f"- {t}: " + ("; ".join(where) if where else self.ui("non compare in nessun documento")))
        self.send("tool_end", rid=rid, code=0, results=[{"page": r["page"], "doc": r["doc"], "snippet": r["snippet"][:300]} for r in picked],
                  presence=presence)
        if presence:
            text += ("\n\nDOVE COMPAIONO QUESTI NOMI (ricerca esatta in tutto il testo di tutti i documenti, è affidabile):\n" +
                     "\n".join(presence))
        if len(docs_) > 1 and shared:
            text += ("\n\nALTRI NOMI PROPRI E SIGLE PRESENTI IN PIÙ DOCUMENTI (elenco automatico, comprende anche autori citati):\n" +
                     "; ".join(f"{w} ({', '.join(label.get(x, x) for x in seen[w])})" for w in shared[:120]))
        premise = self._premise_check(body["model"], st, question, docs_, text) if len(docs_) > 1 and not st["stop"] else ""
        text += "\n\nSono estratti brevi: per il testo completo usa read_document_pages. Cita documento e pagina."
        text += premise     # in fondo, dove il modello lo legge per ultimo
        call = {"function": {"name": "search_document", "arguments": {"query": " · ".join(qs)}}}
        body["messages"].append({"role": "assistant", "content": "", "tool_calls": [call]})
        body["messages"].append({"role": "tool", "tool_name": "search_document", "content": text})
        st["docs_read"] = True

    PREMISE_SCHEMA = {"type": "object", "required": ["documenti"], "properties": {"documenti": {
        "type": "array", "maxItems": 8, "items": {"type": "object",
                                                  "required": ["documento", "secondo_la_scheda", "la_domanda_presume", "coerente", "correzione"],
                                                  "properties": {"documento": {"type": "string"},
                                                                 "secondo_la_scheda": {"type": "string"},
                                                                 "la_domanda_presume": {"type": "string"},
                                                                 "coerente": {"type": "boolean"},
                                                                 "correzione": {"type": "string"}}}}}}

    def _premise_check(self, model, st, question, docs_, extracts):
        """Le domande di confronto spesso danno per scontato qualcosa su un documento ("X sfrutta il sensore a eventi").
        Il modello tende a ragionarci sopra anche se è falso. Qui, documento per documento, si mette accanto ciò che dice
        la scheda (dati, metodo) e ciò che la domanda presume, e si segnalano solo le contraddizioni."""
        fields = ("Citazione breve", "Tipo", "Obiettivo", "Metodo", "Dati e setup")
        cards = "\n\n".join(f"«{d['name']}»:\n" + "\n".join(f"{f}: {self._card_field(d.get('card', ''), f)[:500]}" for f in fields)
                             for d in docs_ if d.get("card"))
        if not cards:
            return ""
        try:
            res = json.loads(self._llm_once(model, [{"role": "user", "content":
                f"DOMANDA DELL'UTENTE:\n{question[:2000]}\n\nSCHEDE DEI DOCUMENTI:\n{cards}\n\n"
                "Per ogni documento che la domanda nomina o a cui si riferisce: scrivi in breve su quali dati lavora e che "
                "metodo usa SECONDO LA SCHEDA; poi cosa la domanda PRESUME su quel documento, anche implicitamente (per "
                "esempio: chiedere quale di due lavori sfrutta meglio un sensore presume che entrambi elaborino i dati di "
                "quel sensore). coerente=false solo se la scheda contraddice o non sostiene quella presunzione; le cose che la "
                "domanda chiede di spiegare o confrontare non sono presunzioni. Se coerente=false, scrivi la correzione con la pagina."}],
                st, self.PREMISE_SCHEMA) or "{}").get("documenti") or []
        except Exception:
            return ""
        bad = [p for p in res if p.get("coerente") is False and str(p.get("correzione", "")).strip()]
        if not bad:
            return ""
        return ("\n\nATTENZIONE: LA DOMANDA CONTIENE UNA PREMESSA SBAGLIATA (controllata sulle schede).\n" +
                "\n".join(f"- {p['correzione']}" for p in bad) +
                "\nLa tua risposta DEVE iniziare con una frase che lo dice all'utente e corregge la premessa; poi rispondi "
                "sulla base di ciò che i documenti dicono davvero, senza ragionare come se la premessa fosse vera.")

    def _doc_wbody(self, body, num_predict=1800):
        return {"model": body["model"], "stream": True, "think": False, "keep_alive": body.get("keep_alive", "5m"),
                "options": {**body.get("options", {}), "temperature": 0.2, "num_predict": num_predict}}

    def _read_part(self, sub, doc, a, b, i, n, question, wbody, st):
        """Un gruppo di pagine letto da un assistente nuovo. Ritorna (riassunto, materiale per la richiesta, errore)."""
        wbody["messages"] = self._lang([{"role": "user", "content": self._prompt(self.DOC_READ_PROMPT.format(
            name=doc["name"], a=a, b=b, total=len(doc["pages"]), i=i + 1, n=n, question=question[:3000] or "(nessuna)",
            text=docmod.page_text(doc, a, b)))}])
        try:
            text, _, _ = self._stream_once(sub, wbody, st)
        except Exception as e:
            return "", "", f"{type(e).__name__}: {e}"
        text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
        m = re.split(r"\n#+\s*" + self._head_re("Per la richiesta") + r"\s*\n", text, maxsplit=1)
        summ = re.sub(r"^#+\s*" + self._head_re("Contenuto") + r"\s*\n", "", m[0].strip()).strip()
        rel = m[1].strip() if len(m) > 1 else ""
        return summ, rel, None if text else "risposta vuota"

    def _doc_read(self, rid, doc, question, st, body):
        """Lettura a parti di un documento grande: un assistente nuovo per ogni gruppo di pagine prende appunti.
        Ritorna il testo per il modello (appunti per la richiesta) e salva la mappa del documento."""
        ctx = int(body.get("options", {}).get("num_ctx", 16384))
        parts = docmod.chunks(doc["pages"], int(ctx * 3.2 * 0.45))
        total = len(doc["pages"])
        plan = [{"title": self.ui("Pagine {a}–{b}", a=a, b=b) if a != b else self.ui("Pagina {a}", a=a),
                 "brief": self.ui("Legge le pagine {a}–{b} di {total}, ne scrive un riassunto per la mappa e raccoglie ciò che "
                                  "serve per la tua richiesta.", a=a, b=b, total=total)}
                for a, b in parts]
        self.send("tool_start", rid=rid, tool="plan", plan_kind="doc", title=self.ui("Lettura di «{name}»", name=doc["name"]),
                  code=self.ui("{total} pagine, lette in {n} parti da assistenti con il contesto pulito", total=total, n=len(parts)),
                  plan=plan)
        wbody = self._doc_wbody(body)
        notes, summaries = [], []
        for i, (a, b) in enumerate(parts):
            if st["stop"]:
                break
            self.send("plan_progress", rid=rid, index=i, status="running")
            t0 = time.time()
            summ, rel, err = self._read_part(f"{rid}:w{i}", doc, a, b, i, len(parts), question, wbody, st)
            if not err:
                summaries.append({"from": a, "to": b, "summary": summ})
                notes.append((a, b, summ, rel))
            self.send("plan_progress", rid=rid, index=i, status="stopped" if st["stop"] else ("error" if err else "done"),
                      error=err, secs=round(time.time() - t0))
        complete = len(summaries) == len(parts) and not st["stop"]
        if complete:
            self.docs.save(doc["id"], map=summaries)
        self.send("tool_end", rid=rid, code=0 if complete else 1)
        per = max(1500, int(ctx * 3.2 * 0.5) // max(1, len(notes)))
        report = "\n\n".join(f"### Pagine {a}-{b}\n**Contenuto:** {self._cut(s, per)}" +
                             (f"\n**Per la richiesta:**\n{self._cut(r, per)}" if r and not r.lower().startswith(("niente di pertinente", "nothing relevant")) else "")
                             for a, b, s, r in notes)
        head = (f"APPUNTI DI LETTURA del documento «{doc['name']}» ({total} pagine), letto a parti da altri assistenti"
                + ("" if complete else f" (lettura INCOMPLETA: lette {len(notes)} parti su {len(parts)})") + ":\n\n")
        tail = ("\n\nOra rispondi alla richiesta dell'utente usando questi appunti e cita le pagine (pag. N). Se ti serve "
                "un dettaglio preciso che negli appunti manca, usa read_document_pages. Non parlare di come è stato letto.")
        return head + (report or "(nessun appunto)") + tail

    @staticmethod
    def _cut(x, n):
        return x if len(x) <= n else x[:n * 3 // 4] + "\n[…]\n" + x[-n // 4:]

    # ---------- 📚 più documenti (paper): una scheda per documento, classificazione d'insieme ----------
    CARD_PROMPT = """{source}

---
Sei uno degli assistenti che studiano una raccolta di {n} documenti (di solito articoli scientifici), uno per
assistente. Il tuo è il documento {i}: «{name}» ({pages} pagine). Chi risponderà all'utente vedrà solo le schede di
tutti, non i testi: la scheda deve essere precisa e completa.

RICHIESTA DELL'UTENTE:
{question}

Compila la SCHEDA in italiano con esattamente queste sezioni, citando la pagina (pag. N) di ogni dato:

## Riferimento
Titolo, autori (il primo e "et al." se sono più di tre), anno, rivista o conferenza, se si ricavano dal testo.
## Citazione breve
Una sola forma breve per citarlo: es. Rossi et al. 2021, oppure il nome breve del metodo e l'anno (es. TEQ 2023). Una sola, senza alternative.
## Tipo
Articolo sperimentale, teorico, rassegna, tesi, manuale o altro.
## Obiettivo
## Metodo
## Dati e setup
## Risultati principali
Elenco puntato con i numeri esatti (metriche, percentuali, confronti con altri metodi) e le pagine.
## Limiti
Quelli dichiarati dagli autori e quelli evidenti.
## Parole chiave
## Per la richiesta
Ciò che in questo documento serve per la richiesta dell'utente, preciso e con le pagine. Se niente: Niente di pertinente."""

    CLASSIFY_PROMPT = """Hai le schede di {n} documenti, compilate da assistenti diversi.

RICHIESTA DELL'UTENTE:
{question}

SCHEDE:
{cards}

Costruisci la visione d'insieme, basandoti solo sulle schede:
- categorie: 2-8 categorie per classificare i documenti e i loro risultati (problema affrontato, approccio, tipo di
  metodo...). Se l'utente ha indicato categorie o criteri, usa quelli.
- documenti: per ognuno (n = numero della scheda) la citazione breve; metodo, dati e risultato chiave in poche parole
  (al massimo 15 parole ciascuno, con i numeri importanti); le sue categorie (nomi esatti).
- risultati: i 5-15 risultati più importanti dell'insieme. Per ognuno: la categoria, i documenti coinvolti (numeri delle
  schede), la relazione (condiviso = più documenti concordano; in contrasto = documenti in disaccordo o con risultati
  diversi; unico = un solo documento) e le pagine come "n:pag" (es. "1:5, 3:7")."""

    CLASSIFY_SCHEMA = {"type": "object", "required": ["categorie", "documenti", "risultati"], "properties": {
        "categorie": {"type": "array", "maxItems": 8, "items": {"type": "object", "required": ["nome", "descrizione"],
                      "properties": {"nome": {"type": "string"}, "descrizione": {"type": "string"}}}},
        "documenti": {"type": "array", "items": {"type": "object", "required": ["n", "citazione", "metodo", "dati", "risultato", "categorie"],
                      "properties": {"n": {"type": "integer"}, "citazione": {"type": "string"}, "metodo": {"type": "string"},
                                     "dati": {"type": "string"}, "risultato": {"type": "string"},
                                     "categorie": {"type": "array", "items": {"type": "string"}}}}},
        "risultati": {"type": "array", "maxItems": 15, "items": {"type": "object",
                      "required": ["testo", "categoria", "documenti", "relazione", "pagine"],
                      "properties": {"testo": {"type": "string"}, "categoria": {"type": "string"},
                                     "documenti": {"type": "array", "items": {"type": "integer"}},
                                     "relazione": {"type": "string", "enum": ["condiviso", "in contrasto", "unico"]},
                                     "pagine": {"type": "string"}}}}}}

    @staticmethod
    def _short_cite(card, fallback):
        """La citazione breve della scheda, una sola: «Zhang et al. 2025 (o BAQ 2025)» → «Zhang et al. 2025»."""
        c = Window._card_field(card, "Citazione breve").split("\n")[0].strip(" .*-")
        c = re.sub(r"\s*\((?:o|oppure|or|aka|alias)\s+[^)]*\)\s*$", "", c, flags=re.I).strip(" .*")
        return c or fallback

    @staticmethod
    def _card_field(card, name):
        m = re.search(rf"^#+\s*{Window._head_re(name)}\s*\n(.*?)(?=^#+\s|\Z)", card or "", flags=re.S | re.M | re.I)
        return m.group(1).strip() if m else ""

    def _papers_read(self, rid, docs_, question, st, body):
        """Più documenti appena allegati: per ognuno un assistente nuovo compila una scheda uguale per tutti (se è
        lungo prima lo legge a parti), poi un passo li classifica e li confronta. Ritorna il materiale per il modello."""
        ctx = int(body.get("options", {}).get("num_ctx", 16384))
        budget = int(ctx * 3.2 * 0.45)
        n = len(docs_)
        plan = [{"title": self.ui("Scheda: {name}", name=d["name"]), "doc": d["name"], "brief": self.ui(
                 "Legge il documento ({pages} pagine) e compila la scheda: riferimento, obiettivo, metodo, dati, risultati con i "
                 "numeri, limiti, ciò che serve per la tua richiesta.", pages=len(d["pages"]))}
                for d in docs_]
        plan.append({"title": self.ui("Classificazione e confronto"), "brief": self.ui(
                     "Mette insieme le schede: categorie, tabella di confronto e risultati principali, indicando dove i documenti "
                     "concordano o sono in contrasto.")})
        self.send("tool_start", rid=rid, tool="plan", plan_kind="papers", title=self.ui("Studio di {n} documenti", n=n),
                  code=self.ui("Un assistente nuovo per ogni documento, poi la visione d'insieme"), plan=plan)
        wbody = self._doc_wbody(body, 2500)
        cards = []
        for i, doc in enumerate(docs_):
            if st["stop"]:
                break
            self.send("plan_progress", rid=rid, index=i, status="running")
            t0 = time.time()
            sub = f"{rid}:w{i}"
            parts = docmod.chunks(doc["pages"], budget)
            err = None
            if len(parts) == 1:
                source = f"TESTO DEL DOCUMENTO «{doc['name']}»:\n\n" + docmod.page_text(doc, 1, len(doc["pages"]))
            else:
                # troppo lungo per una sola lettura: prima appunti a parti, poi la scheda dagli appunti
                notes, summaries = [], []
                for k, (a, b) in enumerate(parts):
                    if st["stop"]:
                        break
                    self.send("delta", rid=sub, content=f"\n\n**Pagine {a}–{b}**\n\n", thinking="")
                    summ, rel, e = self._read_part(sub, doc, a, b, k, len(parts),
                                                   "Raccogli il materiale per una scheda completa del documento (obiettivo, "
                                                   f"metodo, dati, risultati con numeri, limiti). Richiesta dell'utente: {question[:1500]}",
                                                   wbody, st)
                    if not e:
                        summaries.append({"from": a, "to": b, "summary": summ})
                        notes.append(f"### Pagine {a}-{b}\n{summ}\n{rel}")
                if len(summaries) == len(parts):
                    self.docs.save(doc["id"], map=summaries)
                first = docmod.page_text(doc, 1, 1)[:3500]
                source = (f"INIZIO DEL DOCUMENTO «{doc['name']}» (prima pagina, per titolo, autori, anno e sede):\n\n{first}\n\n"
                          f"APPUNTI DI LETTURA DI TUTTO IL DOCUMENTO (letto a parti):\n\n" + "\n\n".join(notes))
                self.send("delta", rid=sub, content="\n\n---\n\n", thinking="")
            card = ""
            if not st["stop"]:
                wbody["messages"] = self._lang([{"role": "user", "content": self._prompt(self.CARD_PROMPT.format(
                    source=source, n=n, i=i + 1, name=doc["name"], pages=len(doc["pages"]), question=question[:3000] or "(nessuna)"))}])
                try:
                    card, _, _ = self._stream_once(sub, wbody, st)
                    card = re.sub(r"<think>.*?</think>", "", card or "", flags=re.S).strip()
                except Exception as e:
                    err = f"{type(e).__name__}: {e}"
            if card:
                self.docs.save(doc["id"], card=card)
                doc["card"] = card
            cards.append(card)
            self.send("plan_progress", rid=rid, index=i, status="stopped" if st["stop"] else ("error" if err or not card else "done"),
                      error=err, secs=round(time.time() - t0))
        # visione d'insieme
        ci = n
        overview, cls = "", {}
        cites = [self._short_cite(c, d["name"]) for c, d in zip(cards, docs_)]
        if not st["stop"] and sum(1 for c in cards if c) >= 2:
            self.send("plan_progress", rid=rid, index=ci, status="running")
            t0 = time.time()
            per = max(1500, int(ctx * 3.2 * 0.55) // n)
            cards_txt = "\n\n".join(f"=== SCHEDA {k + 1}: «{d['name']}» ===\n{self._cut(c, per)}" for k, (c, d) in enumerate(zip(cards, docs_)) if c)
            err = None
            try:
                cls = json.loads(self._llm_once(body["model"], [{"role": "user", "content": self.CLASSIFY_PROMPT.format(
                    n=n, question=question[:3000] or "(nessuna)", cards=cards_txt)}], st, self.CLASSIFY_SCHEMA) or "{}")
                overview = self._overview_md(cls, cites)
            except Exception as e:
                err = f"{type(e).__name__}: {e}"
            self.send("delta", rid=f"{rid}:w{ci}", content=overview or self.ui("Confronto non riuscito ({err}).", err=err), thinking="")
            self.send("plan_progress", rid=rid, index=ci, status="stopped" if st["stop"] else ("error" if err else "done"),
                      error=err, secs=round(time.time() - t0))
        complete = not st["stop"] and all(cards)
        self.send("tool_end", rid=rid, code=0 if complete else 1)
        per = max(1500, int(ctx * 3.2 * 0.4) // n)
        report = "\n\n".join(f"=== DOCUMENTO {k + 1}: «{d['name']}» — citalo come: {cites[k]} ===\n{self._cut(c, per) if c else '(scheda non riuscita)'}"
                             for k, (c, d) in enumerate(zip(cards, docs_)))
        return (f"SCHEDE DEI {n} DOCUMENTI ALLEGATI (compilate da altri assistenti che li hanno letti per intero):\n\n{report}" +
                (f"\n\nVISIONE D'INSIEME (categorie, confronto, risultati principali):\n\n{overview}" if overview else "") +
                "\n\nOra rispondi alla richiesta dell'utente usando schede e visione d'insieme. Cita sempre la fonte come "
                "(Citazione breve, pag. N); quando più documenti dicono cose simili o diverse, dillo esplicitamente. Per un "
                "dato preciso che manca usa search_document o read_document_pages. Non parlare di come sono stati letti.")

    def _overview_md(self, cls, cites):
        def cell(x):
            return re.sub(r"\s+", " ", str(x or "")).replace("|", "/").strip()

        def cite(k):
            return cites[k - 1] if 1 <= k <= len(cites) else f"doc. {k}"
        ui = self.ui
        out = []
        cats = cls.get("categorie") or []
        if cats:
            out.append(ui("### Categorie") + "\n" + "\n".join(f"- **{cell(c.get('nome'))}**: {cell(c.get('descrizione'))}" for c in cats))
        docs_ = cls.get("documenti") or []
        if docs_:
            rows = [ui("| # | Documento | Metodo | Dati | Risultato chiave | Categorie |"), "|---|---|---|---|---|---|"]
            for d in sorted(docs_, key=lambda d: d.get("n", 0)):
                rows.append(f"| {d.get('n')} | {cell(cite(d.get('n', 0)) if cites else d.get('citazione'))} | {cell(d.get('metodo'))} | "
                            f"{cell(d.get('dati'))} | {cell(d.get('risultato'))} | {cell(', '.join(d.get('categorie') or []))} |")
            out.append(ui("### Tabella di confronto") + "\n" + "\n".join(rows))
        res = cls.get("risultati") or []
        if res:
            groups = {}
            for r in res:
                groups.setdefault(cell(r.get("categoria")) or ui("Altro"), []).append(r)
            mark = {"condiviso": ui("concordano"), "in contrasto": ui("⚠ in contrasto"), "unico": ui("un solo documento")}
            lines = [ui("### Risultati principali")]
            for g, items in groups.items():
                lines.append(f"\n**{g}**")
                for r in items:
                    pages = {}
                    for m in re.finditer(r"(\d+)\s*:\s*([\d\s\-–]+)", str(r.get("pagine") or "")):
                        pages.setdefault(int(m.group(1)), []).append(m.group(2).strip())
                    who = "; ".join(cite(k) + (f", {ui('pag.')} {', '.join(pages[k])}" if k in pages else "")
                                    for k in r.get("documenti") or [] if 1 <= k <= len(cites))
                    lines.append(f"- {cell(r.get('testo'))} — {who or ui('fonte non indicata')}" +
                                 f" · *{mark.get(r.get('relazione'), cell(r.get('relazione')))}*")
            out.append("\n".join(lines))
        return "\n\n".join(out)

    def _doc_tool(self, rid, name, args, st, body):
        docs_ = st.get("doc_objs") or []
        if not docs_:
            return {"role": "tool", "tool_name": name, "content": "Nessun documento grande è allegato a questa chat."}
        want = str(args.get("document") or "").strip().lower()
        doc = (next((d for d in docs_ if want and d["name"].lower() == want), None) or
               next((d for d in docs_ if want and (want in d["name"].lower() or d["name"].lower() in want)), None))
        if name == "search_document":
            q = str(args.get("query", "")).strip()
            scope = [doc] if doc else docs_
            label = doc["name"] if doc else (self.ui("tutti i documenti") if len(docs_) > 1 else docs_[0]["name"])
            self.send("tool_start", rid=rid, tool="doc", fn=name, code=q, doc=label)
            res = []
            for d in scope:
                res += [{**r, "doc": d["name"]} for r in docmod.search(d, q, k=6)]
            res.sort(key=lambda r: -r["score"])
            res = res[:8]
            self.send("tool_end", rid=rid, code=0, results=[{"page": r["page"], "doc": r["doc"], "snippet": r["snippet"][:300]} for r in res])
            text = ("\n\n".join(f"[«{r['doc']}», pag. {r['page']}] …{r['snippet']}…" for r in res) +
                    "\n\nPer il testo completo usa read_document_pages con document e pages.") if res else \
                f"Nessuna pagina contiene «{q}». Prova altre parole (anche in inglese, se il documento è in inglese)."
            return {"role": "tool", "tool_name": name, "content": text}
        if not doc:
            if len(docs_) > 1:
                return {"role": "tool", "tool_name": name, "content": "Indica quale documento con document: " +
                        ", ".join(f"«{d['name']}»" for d in docs_)}
            doc = docs_[0]
        total = len(doc["pages"])
        spec = str(args.get("pages", "")).strip()
        rng = docmod.parse_pages(spec, total)
        self.send("tool_start", rid=rid, tool="doc", fn=name, code=spec, doc=doc["name"])
        if not rng:
            self.send("tool_end", rid=rid, code=1, error=self.ui("pagine non valide (il documento ne ha {total})", total=total))
            return {"role": "tool", "tool_name": name, "content": f"Pagine non valide: «{doc['name']}» ha {total} pagine."}
        ctx = int(self.settings.get("num_ctx", 16384))
        limit = int(ctx * 3.2 * 0.3)
        rng = rng[:5]
        text = f"«{doc['name']}»\n\n" + "\n\n".join(docmod.page_text(doc, a, b, limit // len(rng)) for a, b in rng)
        self.send("tool_end", rid=rid, code=0, results=[{"page": a, "to": b} for a, b in rng])
        return {"role": "tool", "tool_name": name, "content": text}

    def _notes_call(self, rid, query):
        self.send("tool_start", rid=rid, tool="notes", code=query)
        if not self.notes.files:
            text = "Indice degli appunti vuoto: l'utente deve indicare le cartelle nelle Impostazioni."
            self.send("tool_end", rid=rid, code=1, results=[])
            return {"role": "tool", "tool_name": "search_notes", "content": text}
        res = self.notes.search(query, k=self.opt("notes_k"))
        self.send("tool_end", rid=rid, code=0, results=[{"path": r["path"], "page": r.get("page"), "snippet": r["text"][:300]} for r in res])
        if not res:
            text = f"Nessun risultato per '{query}'. Prova altre parole chiave."
        else:
            text = "\n\n".join(f"[{n + 1}] File: {r['path']}" + (f" (pagina {r['page']})" if r.get("page") else "") +
                                 f"\n{r['text']}" for n, r in enumerate(res)) + "\n\nCita file (e pagina, se c'è) dei brani che usi."
        return {"role": "tool", "tool_name": "search_notes", "content": text}

    def _ask_call(self, rid, args, st):
        """Mostra la domanda sopra la barra della chat e aspetta che l'utente risponda (o fermi la risposta)."""
        question = str(args.get("question", "")).strip() or "Come preferisci procedere?"
        opts = args.get("options") or []
        if isinstance(opts, str):
            opts = [o.strip() for o in re.split(r"[\n|;]", opts) if o.strip()]
        opts = [str(o).strip() for o in opts if str(o).strip()][:6]
        multiple = bool(args.get("multiple"))
        ev = threading.Event()
        st["ask"] = {"event": ev, "answer": None}
        self.send("tool_start", rid=rid, tool="ask", code=question, options=opts, multiple=multiple)
        while not ev.wait(0.3):
            if st["stop"]:
                break
        answer = st.pop("ask", {}).get("answer")
        if answer is None:
            self.send("tool_end", rid=rid, code=1, answer="")
            return {"role": "tool", "tool_name": "ask_user", "content": "L'utente non ha risposto."}
        self.send("tool_end", rid=rid, code=0, answer=answer)
        return {"role": "tool", "tool_name": "ask_user", "content": (
            f"Risposta dell'utente: {answer}\nOra continua tenendone conto (se è un quiz, valuta la risposta).")}

    def do_ask_answer(self, msg):
        st = self.streams.get(msg.get("rid"))
        ask = st and st.get("ask")
        if ask:
            ask["answer"] = str(msg.get("answer", "")).strip() or "(nessuna risposta)"
            ask["event"].set()

    # ---------- 🔬 ricerca approfondita (research.py) ----------
    def ui(self, text, **kw):
        """Testo per l'interfaccia nella lingua scelta; text è l'originale italiano con i {segnaposto}."""
        if self.settings.get("ui_lang") == "en":
            text = UI_EN.get(text, text)
        return text.format(**kw) if kw else text

    HEADS_EN = {"Riferimento": "Reference", "Citazione breve": "Short citation", "Tipo": "Type", "Obiettivo": "Goal",
                "Metodo": "Method", "Dati e setup": "Data and setup", "Risultati principali": "Main results",
                "Limiti": "Limitations", "Parole chiave": "Keywords", "Per la richiesta": "For the request",
                "Contenuto": "Content"}

    def _prompt(self, text):
        """Prompt interno per un assistente: con l'interfaccia in inglese, titoli delle sezioni e pagine in inglese
        (il codice riconosce i titoli in tutte e due le lingue)."""
        if self.settings.get("ui_lang") != "en":
            return text
        for it, en in self.HEADS_EN.items():
            text = re.sub(rf"^## {re.escape(it)}$", f"## {en}", text, flags=re.M)
        return (text.replace("SCHEDA in italiano", "SCHEDA in inglese").replace("(pag. N)", "(p. N)")
                .replace("(pag. 12)", "(p. 12)").replace("scrivi solo: Niente di pertinente", "scrivi solo: Nothing relevant"))

    @staticmethod
    def _head_re(name):
        return "(?:" + "|".join(re.escape(x) for x in (name, Window.HEADS_EN.get(name, name))) + ")"

    ENGINE_EN = [(" (già attivo)", " (already running)"), (" avviato", " started"), (" · Alpaca chiusa", " · Alpaca closed"),
                 ("Motore Ollama non trovato:", "Ollama engine not found:"),
                 ("(installalo da ollama.com/download o scegli un altro motore nelle Impostazioni)",
                  "(install it from ollama.com/download or pick another engine in Settings)"),
                 ("Ollama si è chiuso subito: vedi data/ollama.log", "Ollama exited right away: see data/ollama.log"),
                 ("Riavvio il motore…", "Restarting the engine…"),
                 ("motore di partenza non trovato: usa \"Aggiorna motore\" per scaricarlo",
                  "starting engine not found: use \"Update engine\" to download it"),
                 ("Copio il motore nella cartella dell'app…", "Copying the engine into the app folder…"),
                 ("La cartella dei modelli dell'app esiste già: la uso così com'è.", "The app's model folder already exists: using it as is."),
                 ("Sposto i modelli nella cartella dell'app…", "Moving the models into the app folder…"),
                 ("Scarico il motore…", "Downloading the engine…"), ("Estraggo…", "Extracting…"), ("annullato", "cancelled"),
                 ("archivio inatteso: manca bin/ollama", "unexpected archive: bin/ollama is missing"),
                 ("nessun pacchetto Linux nell'ultima versione", "no Linux package in the latest release"),
                 ("Non riuscito: ", "Failed: "), (" modelli", " models"), (" modello", " model"),
                 (" non risponde (", " is not responding (")]

    def _engine_text(self, text):
        """Lo stato del motore (scritto da Engine, che non conosce la lingua) nella lingua dell'interfaccia."""
        if self.settings.get("ui_lang") == "en":
            for it, en in self.ENGINE_EN:
                text = text.replace(it, en)
        return text

    LANG_NOTE = "\n\nWrite your output in English, unless the user's request is clearly in another language. Keep any required section headings exactly as given. Write page citations as (p. N), not (pag. N)."

    def _lang(self, messages):
        """Con l'interfaccia in inglese, gli assistenti interni scrivono in inglese (i prompt restano in italiano)."""
        if self.settings.get("ui_lang") == "en" and messages:
            i = next((k for k, m in enumerate(messages) if m.get("role") == "system"), len(messages) - 1)
            messages[i] = dict(messages[i], content=str(messages[i].get("content", "")) + self.LANG_NOTE)
        return messages

    def _llm_once(self, model, messages, st, json_schema=None, on_text=None):
        messages = self._lang(list(messages))
        body = {"model": model, "messages": messages, "stream": bool(on_text), "think": False,
                "keep_alive": self._keep_alive(),
                "options": {"temperature": 0.3, "num_ctx": max(int(self.settings.get("num_ctx", 16384)), 16384)}}
        if json_schema:
            body["format"] = json_schema
        with self.backend.chat(body, timeout=900) as resp:
            st["resp"] = resp
            out = []
            for d in resp:
                if st["stop"]:
                    break
                c = d.get("message", {}).get("content", "")
                if c:
                    out.append(c)
                    if on_text:
                        on_text(c)
            return "".join(out)

    # ---------- 📝 compattazione: i messaggi vecchi diventano un riassunto di lavoro ----------
    COMPACT_PROMPT = """Sei la memoria di lavoro di una chat tra un utente e un assistente. I messaggi qui sotto
non saranno più visibili all'assistente: al loro posto vedrà solo il RIASSUNTO che scrivi tu, insieme agli ultimi
messaggi, che restano interi. Il riassunto deve permettergli di continuare il lavoro senza perdere nulla di utile.

Scrivi il riassunto in italiano (o nella lingua della chat), con queste sezioni, solo quelle che servono:
## Obiettivo
Cosa vuole ottenere l'utente e il contesto (materia, progetto, livello).
## Fatti e dati
Dati numerici, definizioni, risultati di calcoli e di strumenti (Python, ricerche, file letti) che servono ancora.
## Decisioni
Scelte fatte e il perché; alternative scartate.
## Codice e file
Percorsi, nomi di file e funzioni, comandi; i frammenti di codice essenziali ALLA LETTERA, brevi.
## Formule
Le formule importanti in LaTeX ($...$).
## Stato attuale
A che punto siete, cosa si stava facendo per ultimo, cose in sospeso, prossimi passi, domande aperte.
## Preferenze dell'utente
Come vuole le risposte (stile, lingua, livello di dettaglio, cose da evitare).

Regole: elenchi puntati concisi; conserva numeri, nomi e codice esattamente; togli saluti, ripetizioni e tentativi
falliti già superati (annota solo l'errore se è utile non ripeterlo); non inventare nulla; non rispondere all'utente.
Al massimo circa {words} parole."""

    def do_compact(self, msg):
        """Riassume i messaggi vecchi di una chat. Se sono troppi per una volta sola, a pezzi: ogni pezzo aggiorna
        il riassunto del precedente (così funziona anche con chat lunghissime)."""
        cid, model = msg.get("cid"), msg.get("model") or self.settings["model"]
        items, summary = msg.get("items") or [], (msg.get("previous") or "").strip()
        context = (msg.get("context") or "").strip()
        ctx = max(int(self.settings.get("num_ctx", 16384)), 16384)
        st = {"resp": None, "stop": False}
        self.streams["compact-" + str(cid)] = st

        def work():
            nonlocal summary
            try:
                budget = int(ctx * 3.2 * 0.5)          # caratteri di conversazione per ogni passata
                words = max(300, min(1500, int(ctx * 0.12 / 1.4)))
                chunks, cur = [], ""
                for it in items:
                    t = f"### {'UTENTE' if it['role'] == 'user' else 'ASSISTENTE'}\n{it['text'].strip()}\n\n"
                    if len(t) > budget:
                        t = t[:budget // 2] + "\n[…]\n" + t[-budget // 2 + 200:]
                    if cur and len(cur) + len(t) > budget:
                        chunks.append(cur)
                        cur = ""
                    cur += t
                if cur:
                    chunks.append(cur)
                for n, chunk in enumerate(chunks):
                    self.send("compact_progress", cid=cid, step=n + 1, total=len(chunks))
                    user = (f"INIZIO DELLA CONVERSAZIONE (resta intero per l'assistente: NON riassumerlo, serve solo "
                            f"a capire il resto):\n{context}\n\n" if context else "") + \
                        (f"RIASSUNTO FINORA (da aggiornare e integrare):\n{summary}\n\n" if summary else "") + \
                        f"MESSAGGI DA RIASSUMERE:\n\n{chunk}\nScrivi ora il riassunto aggiornato completo."
                    out = self._llm_once(model, [{"role": "system", "content": self.COMPACT_PROMPT.format(words=words)},
                                                 {"role": "user", "content": user}], st)
                    if st["stop"]:
                        raise RuntimeError("interrotta")
                    out = re.sub(r"<think>.*?</think>", "", out or "", flags=re.S).strip()
                    if out:
                        summary = out
                if not summary:
                    raise RuntimeError("il modello non ha scritto il riassunto")
                self.send("compact_done", cid=cid, summary=summary)
            except Exception as e:
                self.send("compact_done", cid=cid, error=str(e))
            finally:
                self.streams.pop("compact-" + str(cid), None)
        threading.Thread(target=work, daemon=True).start()

    def do_research(self, msg):
        rid, model = msg["rid"], msg.get("model") or self.settings["model"]
        st = {"resp": None, "stop": False}
        self.streams[rid] = st
        question, context = str(msg.get("question", "")), str(msg.get("context", ""))[-4000:]

        def work():
            try:
                self.send("tool_start", rid=rid, tool="research", code=question)
                r = research.Research(
                    lambda m, json_schema=None, on_text=None: self._llm_once(model, m, st, json_schema, on_text),
                    lambda state: self.send("research_progress", rid=rid, state=state),
                    lambda: st["stop"],
                    {"key": self.settings.get("web_key", ""), "searxng": self.settings.get("searxng_url", web_tools.SEARXNG_URL)},
                    max_queries=self.opt("research_queries"), max_pages=self.opt("research_pages"))
                buf, last = [], [0.0]

                def on_text(t):
                    buf.append(t)
                    if time.monotonic() - last[0] > 0.05:
                        last[0] = time.monotonic()
                        self.send("delta", rid=rid, content="".join(buf), thinking="")
                        buf.clear()
                first = [True]

                def on_text_first(t):
                    if first[0]:
                        first[0] = False
                        self.send("tool_end", rid=rid, code=0)
                    on_text(t)
                r.run(question, context, on_text_first)
                if buf:
                    self.send("delta", rid=rid, content="".join(buf), thinking="")
                if first[0]:
                    self.send("tool_end", rid=rid, code=1 if st["stop"] else 0)
                self.send("done", rid=rid, stopped=st["stop"], stats={})
            except Exception as e:
                self.send("tool_end", rid=rid, code=1, error=str(e))
                if st["stop"]:
                    self.send("done", rid=rid, stopped=True, stats={})
                else:
                    self.send("done", rid=rid, error=self.ui("Ricerca approfondita non riuscita: {e}", e=e))
            finally:
                self.streams.pop(rid, None)
        threading.Thread(target=work, daemon=True).start()

    # ---------- VS Code: il file aperto nell'editor ----------
    OPEN_FILE_TOOL = {"type": "function", "function": {
        "name": "read_open_file",
        "description": ("Legge il file che l'utente ha aperto nell'editor (VS Code), con i numeri di riga. Nel messaggio "
                        "ne vedi solo una parte: usalo quando ti servono righe prima o dopo, o il file intero."),
        "parameters": {"type": "object", "properties": {
            "start_line": {"type": "integer", "description": "Prima riga (da 1), facoltativa"},
            "end_line": {"type": "integer", "description": "Ultima riga, facoltativa"},
        }}}}

    def _open_file_call(self, rid, args, st):
        f = st.get("open_file")
        if not f:
            return {"role": "tool", "tool_name": "read_open_file", "content": "Nessun file aperto nell'editor."}
        p = Path(f)
        a, b = args.get("start_line"), args.get("end_line")
        self.send("tool_start", rid=rid, tool="fs", fs="read_file", code=p.name + (f" {a or 1}-{b or ''}" if a or b else ""))
        try:
            out = agent_tools.read_file(p.parent, p.name, a, b)
        except Exception as e:
            self.send("tool_end", rid=rid, code=1, error=str(e))
            return {"role": "tool", "tool_name": "read_open_file", "content": f"Errore: {e}"}
        self.send("tool_end", rid=rid, code=0, output=out[:6000])
        return {"role": "tool", "tool_name": "read_open_file", "content": out}

    # ---------- modalità agente: file della cartella di lavoro ----------
    def _agent_call(self, rid, name, args, st):
        def reply(text):
            return {"role": "tool", "tool_name": name, "content": text}
        root = st.get("workdir")
        moves = [(str(m.get("from", "")), str(m.get("to", ""))) for m in args.get("moves") or [] if isinstance(m, dict)]
        summary = {"list_files": args.get("path") or ".", "read_file": args.get("path", ""),
                   "search_files": args.get("pattern", ""), "write_file": args.get("path", ""),
                   "edit_file": args.get("path", ""), "run_command": args.get("command", ""),
                   "scan_papers": args.get("path") or ".",
                   "move_files": self.ui("{n} file", n=len(moves))}[name]
        info = {"tool": "fs", "fs": name, "code": str(summary)}
        if not root:
            self.send("tool_start", rid=rid, **info)
            self.send("tool_end", rid=rid, code=1, error=self.ui("nessuna cartella di lavoro"))
            return reply("Nessuna cartella di lavoro: l'utente deve sceglierla (pulsante 📂) e riprovare.")
        try:
            if name in ("list_files", "read_file", "search_files", "scan_papers"):
                self.send("tool_start", rid=rid, **info)
                if name == "scan_papers":
                    entries, dups = papers.scan(agent_tools.resolve(root, args.get("path") or "."), Path(root).resolve())
                    out = papers.report(entries, dups)
                    self.send("tool_end", rid=rid, code=0, output=out[:6000])
                    return reply(out[:60000])
                if name == "list_files":
                    out = agent_tools.list_files(root, args.get("path") or ".", args.get("depth") or 3)
                elif name == "read_file":
                    out = agent_tools.read_file(root, args.get("path", ""), args.get("start_line"), args.get("end_line"))
                else:
                    out = agent_tools.search_files(root, str(args.get("pattern", "")), str(args.get("glob") or ""))
                self.send("tool_end", rid=rid, code=0, output=out[:6000])
                return reply(out)

            kind = agent_tools.NEEDS_APPROVAL[name]
            if name == "run_command":
                preview = str(args.get("command", "")).strip()
                if not preview:
                    raise agent_tools.AgentError("comando vuoto")
            elif name == "move_files":
                pairs = papers.plan_moves(root, moves)
                base = Path(root).resolve()
                rel_pairs = [(Path(os.path.relpath(a, base)).as_posix(), Path(os.path.relpath(b, base)).as_posix()) for a, b in pairs]
                preview = "\n".join(f"{a}  →  {b}" for a, b in rel_pairs)
            else:
                if name == "write_file":
                    target, before, after = agent_tools.plan_write(root, args.get("path", ""), args.get("content", ""))
                else:
                    target, before, after = agent_tools.plan_edit(root, args.get("path", ""), args.get("old_text", ""),
                                                                  args.get("new_text", ""))
                rel = os.path.relpath(target, Path(root).resolve())
                info["code"] = rel
                preview = agent_tools.diff_text(before, after, rel) if before is not None else after
                if before is not None and before == after:
                    self.send("tool_start", rid=rid, **info)
                    self.send("tool_end", rid=rid, code=0, output=self.ui("(nessuna differenza)"))
                    return reply("Il file è già così: nessuna modifica.")
            # approvazione dell'utente, se non l'ha data per tutta la chat
            approved_by = "auto"
            if not st.get("auto", {}).get(kind):
                ev = threading.Event()
                st["approve"] = {"event": ev, "answer": None}
                self.send("tool_start", rid=rid, approve=kind, preview=preview[:20000],
                          new_file=(name == "write_file" and before is None), **info)
                while not ev.wait(0.3):
                    if st["stop"]:
                        break
                ans = st.pop("approve", {}).get("answer") or {"choice": "no"}
                if ans["choice"] == "no":
                    why = str(ans.get("reason") or "").strip()
                    self.send("tool_end", rid=rid, code=1, denied=True, error=why)
                    return reply("L'utente ha RIFIUTATO questa azione" + (f", con questo motivo: {why}" if why else "") +
                                 ". Non riprovarla uguale: chiedi o proponi un'alternativa.")
                if ans["choice"] == "always":
                    st.setdefault("auto", {})[kind] = True
                approved_by = ans["choice"]
            else:
                self.send("tool_start", rid=rid, preview=preview[:20000], **info)

            if name == "run_command":
                def on_out(text):
                    self.send("tool_out", rid=rid, stream="stdout", text=text)
                rc, out = agent_tools.run_command(
                    root, preview, timeout=float(self.opt("run_timeout")), on_output=on_out,
                    register=lambda p: self.runs.__setitem__(rid, p),
                    python=self.settings.get("python") or default_python())
                self.runs.pop(rid, None)
                self.send("tool_end", rid=rid, code=rc, approved=approved_by)
                if len(out) > 8000:
                    out = out[:3000] + "\n...[output troncato]...\n" + out[-4500:]
                return reply(f"exit code {rc}\n{out or '(nessun output)'}")
            if name == "move_files":
                papers.apply_moves(pairs)
                self.send("tool_end", rid=rid, code=0, approved=approved_by, moves=rel_pairs, workdir=root)
                return reply(f"Fatto: {len(pairs)} file spostati o rinominati.")
            agent_tools.apply_write(target, after)
            # per ↺ Annulla: il contenuto di prima (se non è enorme)
            undo = before if before is None or len(before) < 400_000 else False
            self.send("tool_end", rid=rid, code=0, approved=approved_by, path=rel, before=undo, workdir=root)
            n_add = sum(1 for x in preview.split("\n") if x.startswith("+") and not x.startswith("+++")) if before is not None else len(after.split("\n"))
            return reply(f"Fatto: {rel} {'creato' if before is None else 'modificato'} ({n_add} righe nuove/cambiate).")
        except agent_tools.AgentError as e:
            self.send("tool_start", rid=rid, **info)
            self.send("tool_end", rid=rid, code=1, error=str(e))
            return reply(f"Errore: {e}")
        except OSError as e:
            self.send("tool_end", rid=rid, code=1, error=str(e))
            return reply(f"Errore: {e}")

    def do_agent_answer(self, msg):
        st = self.streams.get(msg.get("rid"))
        ap = st and st.get("approve")
        if ap:
            ap["answer"] = {"choice": msg.get("choice", "no"), "reason": msg.get("reason", "")}
            ap["event"].set()

    def do_agent_undo(self, msg):
        if msg.get("moves"):
            try:
                pairs = [(agent_tools.resolve(msg["workdir"], a), agent_tools.resolve(msg["workdir"], b)) for a, b in msg["moves"]]
                papers.undo_moves(pairs)
                self.send("agent_undone", step=msg.get("step"), ok=True)
                self.send("toast", text=self.ui("Spostamenti annullati: i file sono tornati com'erano"))
            except Exception as e:
                self.send("toast", text=self.ui("Impossibile annullare: {e}", e=e))
            return
        try:
            agent_tools.restore(msg["workdir"], msg["path"], msg.get("before"))
            self.send("agent_undone", step=msg.get("step"), ok=True)
            self.send("toast", text=f"Annullato: {msg['path']}")
        except Exception as e:
            self.send("toast", text=self.ui("Impossibile annullare: {e}", e=e))

    def do_pick_folder(self, msg):
        start = msg.get("start") or str(Path.home() / "Progetti")
        self.ask_folder(self.ui("Cartella su cui lavora l'agente"), start, lambda p: self.send("workdir", path=str(p)))

    def _web_call(self, rid, name, args):
        if name == "web_search":
            query = str(args.get("query", "")).strip()
            self.send("tool_start", rid=rid, tool="web", code=query)
            try:
                res, via = web_tools.search(query, k=self.opt("web_k"), key=self.settings.get("web_key", ""),
                                            searxng=self.settings.get("searxng_url", web_tools.SEARXNG_URL)) if query else ([], "")
            except Exception as e:
                self.send("tool_end", rid=rid, code=1, error=str(e), results=[])
                return {"role": "tool", "tool_name": name, "content": f"Ricerca non riuscita: {e}"}
            self.send("tool_end", rid=rid, code=0, results=res, via=via)
            if not res:
                return {"role": "tool", "tool_name": name, "content": "Nessun risultato: prova parole diverse."}
            return {"role": "tool", "tool_name": name, "content": "\n\n".join(
                f"[{n + 1}] {r['title']}\n{r['url']}\n{r['snippet']}" for n, r in enumerate(res))}
        url = str(args.get("url", "")).strip()
        self.send("tool_start", rid=rid, tool="page", code=url)
        try:
            title, text, final = web_tools.fetch(url, max_chars=self.opt("web_page_chars"))
        except Exception as e:
            self.send("tool_end", rid=rid, code=1, error=str(e))
            return {"role": "tool", "tool_name": name, "content": f"Impossibile leggere {url}: {e}"}
        self.send("tool_end", rid=rid, code=0, results=[{"path": final, "title": title, "snippet": text[:300]}])
        return {"role": "tool", "tool_name": name, "content": f"Titolo: {title}\nIndirizzo: {final}\n\n{text or '(pagina vuota)'}"}

    def _free_vram(self):
        """Scarica dalla GPU i modelli di Ollama: servono ~8 GB liberi per generare."""
        if self.backend.openai:          # un server esterno gestisce da sé la memoria della GPU
            return
        try:
            with urllib.request.urlopen(self.engine.url("/api/ps"), timeout=3) as r:
                loaded = [m["name"] for m in json.load(r).get("models", [])]
            for name in loaded:
                req = urllib.request.Request(self.engine.url("/api/generate"), headers={"Content-Type": "application/json"},
                                             data=json.dumps({"model": name, "keep_alive": 0}).encode())
                urllib.request.urlopen(req, timeout=30).read()
            if loaded:
                time.sleep(0.5)
        except Exception:
            pass

    def _image_call(self, rid, args):
        prompt = str(args.get("prompt", "")).strip()
        size = args.get("format") or "quadrata"
        self.send("tool_start", rid=rid, tool="image", code=prompt)
        if not prompt:
            self.send("tool_end", rid=rid, code=1, error=self.ui("prompt vuoto"))
            return {"role": "tool", "tool_name": "generate_image", "content": "Errore: prompt vuoto."}
        try:
            seed = int(args.get("seed", -1))
        except (TypeError, ValueError):
            seed = -1
        try:
            self._free_vram()
            path, seed, secs = self.imagegen.generate(
                rid, prompt, size=size, seed=seed, steps=self.opt("image_steps"),
                on_progress=lambda i, n: self.send("tool_progress", rid=rid, step=i, total=n))
        except Exception as e:
            self.send("tool_end", rid=rid, code=1, error=str(e))
            return {"role": "tool", "tool_name": "generate_image", "content": f"Errore nella generazione: {e}"}
        self.send("tool_end", rid=rid, code=0, image={"path": str(path), "seed": seed, "size": size,
                                                       "secs": round(secs, 1)})
        return {"role": "tool", "tool_name": "generate_image", "content": (
            f"Immagine generata e già mostrata all'utente (formato {size}, seed {seed}, {secs:.0f} s). "
            "Non puoi vederla: in una o due frasi di' cosa hai chiesto di disegnare e proponi eventuali "
            "modifiche. Non inserire link o markdown di immagini.\n"
            f"File dell'immagine: {path} (per metterla in un documento Word o PowerPoint usa questo percorso "
            "in run_python, per esempio slide.shapes.add_picture(percorso, ...))")}

    def _output_path(self, p):
        """Solo i file prodotti dal codice (data/outputs) o le immagini generate: niente percorsi qualunque dalla pagina."""
        p = Path(p).resolve()
        for base in (DATA / "outputs", DATA / "images"):
            if p.is_relative_to(base.resolve()) and p.is_file():
                return p
        raise ValueError("file non disponibile")

    def do_open_output(self, msg):
        try:
            self.open_uri(self._output_path(msg["path"]).as_uri())
        except (ValueError, OSError) as e:
            self.send("toast", text=self.ui("Impossibile aprire: {e}", e=e))

    def do_save_output(self, msg):
        try:
            src = self._output_path(msg["path"])
        except ValueError as e:
            self.send("toast", text=self.ui("Impossibile salvare: {e}", e=e))
            return

        def done(p):
            shutil.copyfile(src, p)
            self.send("toast", text=self.ui("Salvato: {p}", p=p))
        self.ask_save(src.name, done)

    # ---------- 🖥 leggere lo schermo: una cattura scelta dall'utente diventa un'immagine allegata ----------
    def window_hidden(self, hidden):
        """Le shell che catturano lo schermo intero (Windows) riducono la finestra; con la scelta interattiva no."""

    def do_screen_capture(self, msg):
        def work():
            full = sys.platform == "win32"
            if full:
                self.window_hidden(True)
                time.sleep(0.6)
            try:
                data = screen.capture()
            except screen.ScreenError as e:
                self.send("screen_shot", error=str(e))
                return
            except Exception as e:  # noqa: BLE001 — qualunque guasto del sistema diventa un messaggio
                self.send("screen_shot", error=str(e))
                return
            finally:
                if full:
                    self.window_hidden(False)
            if data is None:
                self.send("screen_shot", cancelled=True)
            else:
                self.send("screen_shot", data=base64.b64encode(data).decode())
        threading.Thread(target=work, daemon=True).start()

    def do_save_image(self, msg):
        src = Path(msg["path"])

        def done(p):
            shutil.copyfile(src, p)
            self.send("toast", text=f"Salvata: {p}")
        self.ask_save(src.name, done)

    def do_stop(self, msg):
        st = self.streams.get(msg["rid"])
        if st:
            st["stop"] = True
            try:
                if st["resp"]:
                    st["resp"].close()
            except Exception:
                pass
        self._kill_run(msg["rid"])
        self.imagegen.stop(msg["rid"])

    # ---------- esecuzione codice ----------
    RUNNERS = {
        "python": ("main.py", lambda s, f: [s["python"], "-u", f]),
        "py": ("main.py", lambda s, f: [s["python"], "-u", f]),
        "bash": ("main.sh", lambda s, f: ["bash", f]),
        "sh": ("main.sh", lambda s, f: ["bash", f]),
        "shell": ("main.sh", lambda s, f: ["bash", f]),
        "javascript": ("main.js", lambda s, f: ["node", f]),
        "js": ("main.js", lambda s, f: ["node", f]),
        # C e C++: compila con gcc/g++ (avvisi attivi, librerie grafiche collegate da sole) e, se riesce, esegue
        **{k: ("main.cpp", lambda s, f: _cc_cmd("g++", "-std=c++23", f)) for k in ("cpp", "c++", "cc", "cxx")},
        "c": ("main.c", lambda s, f: _cc_cmd("gcc", "-std=c17", f)),
    }
    MPL_PRELUDE = (
        "import os as _o\n_o.environ.setdefault('MPLBACKEND','Agg')\n"
        "try:\n import matplotlib.pyplot as _p\n _n=[0]\n"
        " def _show(*a,**k):\n  for f in _p.get_fignums():\n   _n[0]+=1; _p.figure(f).savefig(f'figura_{_n[0]}.png',dpi=110,bbox_inches='tight')\n  _p.close('all')\n"
        " _p.show=_show\n import atexit; atexit.register(_show)\nexcept Exception:\n pass\n"
    )

    def exec_code(self, lang, code, on_line, key, sandbox=False, timeout=120.0, interactive=False):
        """Esegue codice in una cartella temporanea. Ritorna (exit code, immagini prodotte)."""
        fname, cmd = self.RUNNERS[lang]
        work = Path(tempfile.mkdtemp(prefix="studiolo-run-"))
        src = work / fname
        extra_env = {}
        if lang in ("python", "py") and ("matplotlib" in code or "pyplot" in code):
            # plt.show() -> PNG invece di finestre; in sitecustomize così i numeri di riga restano giusti
            (work / "sitecustomize.py").write_text(self.MPL_PRELUDE)
            extra_env["PYTHONPATH"] = str(work)
        src.write_text(code)
        argv = cmd(self.settings, str(src))
        if sandbox and shutil.which("bwrap"):
            # isolato: niente rete, tutto il sistema in sola lettura tranne la cartella di lavoro
            argv = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
                    "--bind", str(work), str(work), "--chdir", str(work), "--unshare-net",
                    "--unshare-pid", "--die-with-parent", "--setenv", "HOME", str(work), "--"] + argv
        images, rc = [], -1
        try:
            p = subprocess.Popen(argv, cwd=work, stdin=subprocess.PIPE if interactive else subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0, **osutil.group_kwargs(),
                                 env={**os.environ, "MPLBACKEND": "Agg", "PYTHONUNBUFFERED": "1", **extra_env})
            self.runs[key] = p

            def pump(pipe, name):
                # a pezzi e non a righe: così le domande senza "a capo" (es. "Inserisci n: ") si vedono subito
                dec = codecs.getincrementaldecoder("utf-8")(errors="replace")
                while True:
                    chunk = os.read(pipe.fileno(), 4096)
                    if not chunk:
                        break
                    text = dec.decode(chunk)
                    if text:
                        on_line(name, text)
            ts = [threading.Thread(target=pump, args=(p.stdout, "out"), daemon=True),
                  threading.Thread(target=pump, args=(p.stderr, "err"), daemon=True)]
            for t in ts:
                t.start()
            try:
                rc = p.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                osutil.kill_tree(p.pid, hard=True)
                rc = p.wait()
                on_line("err", f"\n[interrotto: superati {int(timeout)} s]\n")
            for t in ts:
                t.join(timeout=2)
            for f in sorted(work.iterdir()):
                ext = f.suffix.lower()
                if ext in (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp") and f.stat().st_size < 15_000_000:
                    mime = "image/svg+xml" if ext == ".svg" else f"image/{ext[1:].replace('jpg', 'jpeg')}"
                    images.append({"name": f.name, "src": f"data:{mime};base64," + base64.b64encode(f.read_bytes()).decode()})
            # documenti creati dal codice (Word, Excel, PowerPoint, PDF, CSV…): si tengono in data/outputs
            # e compaiono come file da aprire o salvare
            made = [f for f in work.rglob("*") if f.is_file() and f.suffix.lower() in OUTPUT_EXT
                    and "__pycache__" not in f.parts and f.name not in (fname, "sitecustomize.py")
                    and not any(x.startswith(".") for x in f.relative_to(work).parts)   # cache (.cache/matplotlib…)
                    and f.stat().st_size < 200_000_000]
            if made:
                keep = DATA / "outputs" / work.name.replace("studiolo-run-", "")
                for f in made[:20]:
                    dest = keep / f.relative_to(work)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, dest)
                    images.append({"name": str(f.relative_to(work)), "file": str(dest), "size": dest.stat().st_size})
        except FileNotFoundError as e:
            on_line("err", f"Interprete non trovato: {e.filename}\n")
        finally:
            self.runs.pop(key, None)
            shutil.rmtree(work, ignore_errors=True)
        return rc, images

    def do_run(self, msg):
        runid, lang = msg["runid"], (msg.get("lang") or "").lower()
        if lang not in self.RUNNERS:
            self.send("run_out", runid=runid, stream="err", text=self.ui("Linguaggio '{lang}' non eseguibile\n", lang=lang))
            self.send("run_end", runid=runid, code=-1, images=[])
            return

        def work():
            rc, images = self.exec_code(
                lang, msg["code"], lambda s, t: self.send("run_out", runid=runid, stream=s, text=t),
                key=runid, interactive=True,
                # i programmi con una finestra (SFML, SDL, raylib...) restano aperti finché li chiudi tu
                timeout=None if lang in ("cpp", "c++", "cc", "cxx", "c") and cc_libs(msg["code"])[0]
                else float(self.opt("run_timeout")))
            self.send("run_end", runid=runid, code=rc, images=images)
        threading.Thread(target=work, daemon=True).start()

    def _kill_run(self, key):
        p = self.runs.get(key)
        if p and p.poll() is None:
            try:
                osutil.kill_tree(p.pid, hard=True)
            except Exception:
                pass

    def do_run_stdin(self, msg):
        """Testo scritto dall'utente nella casella di input di un programma in esecuzione."""
        p = self.runs.get(msg["runid"])
        if not p or p.poll() is not None or not p.stdin:
            return
        try:
            if msg.get("eof"):
                p.stdin.close()
            else:
                p.stdin.write(msg.get("text", "").encode())
        except (BrokenPipeError, ValueError, OSError):
            pass

    def do_run_stop(self, msg):
        self._kill_run(msg["runid"])

    # ---------- 📄 studio di un PDF affiancato alla chat ----------
    def do_pdf_study_open(self, msg):
        start = Path(self.settings.get("last_pdf_dir") or Path.home() / "Documenti")
        self.ask_open(self.ui("PDF da studiare accanto alla chat"), start, {"PDF": ["pdf"]},
                      lambda p: self._pdf_study_load(str(p)))

    def do_pdf_study_load(self, msg):
        self._pdf_study_load(msg["path"])

    def _pdf_study_load(self, path):
        try:
            pages, title = pdfutil.info(path)
        except Exception as e:
            self.send("toast", text=self.ui("Impossibile aprire il PDF: {e}", e=e))
            return
        self.settings["last_pdf_dir"] = str(Path(path).parent)
        save_json(SETTINGS_FILE, self.settings)
        self.send("pdf_study", path=path, name=Path(path).name, title=title, pages=pages)

    PDF_CACHE = Path(tempfile.gettempdir()) / "studiolo-pdf"

    def do_pdf_study_page(self, msg):
        """Immagine di una pagina (PNG come data URL), resa con pdftoppm e tenuta in cache."""
        path, n, dpi = msg["path"], int(msg["page"]), int(msg.get("dpi") or 110)

        def work():
            try:
                st = os.stat(path)
                key = hashlib.sha1(f"{path}:{st.st_mtime}:{dpi}".encode()).hexdigest()[:16]
                self.PDF_CACHE.mkdir(exist_ok=True)
                png = self.PDF_CACHE / f"{key}-{n}.png"
                if not png.exists():
                    pdfutil.render(path, n, dpi, png)
                data = base64.b64encode(png.read_bytes()).decode()
                self.send("pdf_study_page", path=path, page=n, dpi=dpi, data=data)
            except Exception as e:
                self.send("pdf_study_page", path=path, page=n, dpi=dpi, error=str(e))
        threading.Thread(target=work, daemon=True).start()

    def do_pdf_study_text(self, msg):
        path, n = msg["path"], int(msg["page"])

        def work():
            try:
                text = pdfutil.text(path, n, n)
                text = "\n".join(x.rstrip() for x in text.splitlines()).strip()
            except Exception:
                text = ""
            self.send("pdf_study_text", path=path, page=n, text=text[:12000])
        threading.Thread(target=work, daemon=True).start()

    def do_pdf_text(self, msg):
        def work():
            # una cartella e non un file temporaneo aperto: su Windows un file aperto non si rilegge per nome
            with tempfile.TemporaryDirectory(prefix="studiolo-pdf-") as tmp:
                f = types.SimpleNamespace(name=str(Path(tmp) / "allegato.pdf"))
                Path(f.name).write_bytes(base64.b64decode(msg["data"]))
                err = ""
                try:
                    text = pdfutil.text(f.name)   # PDF un po' rovinato ma con testo: meglio quello che niente
                except pdfutil.PdfError as e:
                    text, err = "", {
                        "password": self.ui("{name} è protetto da password: aprilo, salvane una copia senza password e allegala di nuovo.", name=msg["name"]),
                        "missing": self.ui("pdftotext non installato (pacchetto poppler-utils)"),
                        "timeout": self.ui("estrazione troppo lenta"),
                    }.get(e.kind) or self.ui("{name} non sembra un PDF valido, o è danneggiato.", name=msg["name"])
                except Exception:
                    text, err = "", self.ui("{name} non sembra un PDF valido, o è danneggiato.", name=msg["name"])
                pages = [self._clean_text(p) for p in text.split("\f")]
                text = "\n\n".join(p for p in pages if p.strip())
                if not err and len(text.strip()) < 30:
                    # PDF scansionato: OCR se c'è tesseract, altrimenti pagine come immagini per gemma
                    self.send("toast", text=self.ui("{name}: PDF scansionato, leggo le pagine…", name=msg["name"]))
                    text, images, err = self._scanned_pdf(f.name)
                    if images:
                        self.send("pdf_images", name=msg["name"], images=images)
                        return
                    pages = re.split(r"--- pagina \d+ ---\n?", text)[1:] or [text]
                # l'originale resta in data/files: serve per tradurlo intero (translate_document)
                keep = ""
                if not err:
                    try:
                        keep = str(datafile.store(DATA / "files", msg["name"], Path(f.name).read_bytes()))
                    except OSError:
                        pass
            self._text_attachment(msg["name"], text, pages, err, file=keep)
        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def _clean_text(text):
        # -layout allinea le colonne con molti spazi: bastano due (meno token, stesso significato)
        text = "\n".join(re.sub(r" {3,}", "  ", line.rstrip()) for line in text.splitlines())
        while "\n\n\n" in text:
            text = text.replace("\n\n\n", "\n\n")
        return text

    def _big_limit(self):
        """Oltre questi token un allegato non va intero nel messaggio: si legge a parti."""
        return int(int(self.settings.get("num_ctx", 16384)) * 0.45)

    def _text_attachment(self, name, text, pages, err="", file=""):
        """Ogni PDF diventa anche un documento salvato (per pagine): se è piccolo arriva anche il testo, e la chat
        decide al momento dell'invio se gli allegati stanno interi nel messaggio o vanno letti a parti."""
        if not err and text.strip():
            try:
                info = self.docs.store(name, pages)
                extra = {"file": file} if file else {}
                if docmod.tokens(text) > self._big_limit():
                    self.send("pdf_text", name=name, doc=info, **extra)
                else:
                    self.send("pdf_text", name=name, doc=info, text=text, **extra)
                return
            except Exception as e:
                err = f"impossibile salvare il documento: {e}"
        self.send("pdf_text", name=name, text=text, error=err)

    def do_doc_store(self, msg):
        """Un file di testo grande allegato dalla chat: diviso in "pagine" e salvato come documento."""
        text = str(msg.get("text", ""))
        self._text_attachment(msg.get("name", "documento.txt"), text, docmod.split_text_pages(text))

    def do_export_pdf(self, msg):
        def done(p):
            if p is None:
                self.send("print_done")
            else:
                self.export_pdf_to(Path(p))
        self.ask_save(msg.get("name", "chat.pdf"), done, cancel=True)

    MAX_SCAN_PAGES = 8

    def _scanned_pdf(self, pdf):
        """Ritorna (testo OCR, immagini base64, errore)."""
        with tempfile.TemporaryDirectory(prefix="studiolo-pdf-") as d:
            tess = shutil.which("tesseract")
            dpi = "200" if tess else "110"
            try:
                pages = pdfutil.render_pages(pdf, int(dpi), 40 if tess else self.MAX_SCAN_PAGES, d)
            except Exception as e:
                return "", [], f"impossibile leggere le pagine: {e}"
            if not pages:
                return "", [], "PDF senza pagine leggibili"
            if tess:
                out = []
                for n, pg in enumerate(pages, 1):
                    r = subprocess.run([tess, str(pg), "-", "-l", "ita+eng"], capture_output=True, text=True, timeout=120)
                    out.append(f"--- pagina {n} ---\n{r.stdout.strip()}")
                text = "\n\n".join(out)
                if len(re.sub(r"--- pagina \d+ ---|\s", "", text)) > 30:
                    return text, [], ""
            imgs = [base64.b64encode(pg.read_bytes()).decode() for pg in pages[:self.MAX_SCAN_PAGES]]
            return "", imgs, ""

    # ---------- dettatura ----------
    def do_dictate_start(self, msg):
        ok, info = (True, "") if voicemod.available() else self.dictation.available()
        if not ok:
            self.send("dictation", error=info)
            return
        try:
            self.dictation.start(warm=not voicemod.available())
            if voicemod.available():
                self.voice.warm()
            self.send("dictation", recording=True)
        except Exception as e:
            self.send("dictation", error=f"microfono: {e}")

    def do_dictate_stop(self, msg):
        wav = self.dictation.stop()
        if not wav:
            return
        self.send("dictation", transcribing=True)

        def work():
            lang = self.settings.get("dictation_lang", "auto")
            if voicemod.available():   # Whisper dell'app (faster-whisper), senza Alpaca
                try:
                    r = self.voice.transcribe(wav, lang)
                except Exception as e:
                    r = {"error": str(e)}
                finally:
                    wav.unlink(missing_ok=True)
                r = {k: v for k, v in r.items() if k in ("text", "lang", "error")}
            else:
                r = self.dictation.transcribe(wav, lang)
            self.send("dictation", **r)
        threading.Thread(target=work, daemon=True).start()

    def do_dictate_cancel(self, msg):
        self.dictation.cancel()
        self.send("dictation", cancelled=True)

    def do_save_file(self, msg):

        def done(p):
            data = msg["data"]
            raw = base64.b64decode(data.split(",", 1)[1]) if data.startswith("data:") else data.encode()
            Path(p).write_bytes(raw)
            self.send("toast", text=f"Salvato: {p}")
        self.ask_save(msg.get("name", "file.txt"), done)

    # ---------- chiusura ----------
    def shutdown(self, *_):
        self._closing = True
        for st in list(self.streams.values()):
            st["stop"] = True
        for p in list(self.runs.values()):
            try:
                osutil.kill_tree(p.pid, hard=True)
            except Exception:
                pass
        self.imagegen.stop()
        if self._keep_alive() != self.PINNED:
            self.engine.stop()       # con il modello "fissato" in memoria il motore resta acceso: lo ferma solo ⏻
        self.dictation.shutdown()
        if self.conv:
            self.conv.stop()
        self.voice.shutdown()
        self.do_speak_stop({})
        return False


Window = Studio   # nome storico, usato dalle prove


def main():
    """Linux con GTK4 e WebKitGTK: shell_gtk. Altrimenti (Windows, macOS, o STUDIOLO_SHELL=webview): pywebview."""
    if "--vscode" in sys.argv:
        # avviato dall'estensione di VS Code (app impacchettata): niente finestra, solo il programma
        import shell_vscode
        return shell_vscode.run()
    CHATS.mkdir(parents=True, exist_ok=True)
    migrate_chat_files()
    want = os.environ.get("STUDIOLO_SHELL", "")
    if want != "webview" and sys.platform.startswith("linux"):
        try:
            import shell_gtk
        except (ImportError, ValueError) as e:
            if want == "gtk":
                raise
            print(f"GTK non disponibile ({e}): uso pywebview", file=sys.stderr)
        else:
            return shell_gtk.run(sys.argv)
    import shell_webview
    return shell_webview.run()


if __name__ == "__main__":
    sys.exit(main())
