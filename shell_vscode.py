"""Studiolo dentro VS Code: nessuna finestra, solo il programma. L'estensione (cartella vscode/) mostra la pagina
in un pannello e parla con questo processo a righe JSON:

  da VS Code (stdin):   {"t": "msg", "s": "<messaggio della pagina>"}
                        {"t": "reply", "id": 3, "path": "/percorso" | null}     risposta a un dialogo
  verso VS Code (stdout): {"t": "js", "js": "..."}                             da eseguire nella pagina
                        {"t": "dialog", "id": 3, "kind": "folder"|"open"|"save", ...}
                        {"t": "open_editor", "path": "..."}                    file di testo: si apre nell'editor
                        {"t": "ready"}

stdout è riservato al protocollo: tutto quello che il programma (o un processo figlio) stampa va su stderr.
"""
import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path



def _std_fds():
    """L'app impacchettata per Windows è "a finestra": Python non apre stdin/stdout/stderr anche se VS Code passa i
    suoi tubi. Li prendiamo dagli handle che Windows ha dato al processo."""
    if sys.platform != "win32":
        return
    import ctypes
    import msvcrt
    for n, h_id, mode in ((0, -10, os.O_RDONLY), (1, -11, os.O_WRONLY), (2, -12, os.O_WRONLY)):
        try:
            os.fstat(n)
            continue
        except OSError:
            pass
        h = ctypes.windll.kernel32.GetStdHandle(h_id)
        if h and h != -1:
            os.dup2(msvcrt.open_osfhandle(h, mode | os.O_BINARY), n)
    if sys.stdin is None:
        sys.stdin = os.fdopen(0, "r", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = os.fdopen(2, "w", encoding="utf-8", buffering=1)


_std_fds()
# il canale col protocollo è una copia di stdout; il vero stdout (fd 1) diventa stderr per tutti, figli compresi
_proto = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
os.dup2(2, 1)
sys.stdout = sys.stderr

import studiolo  # noqa: E402

studiolo.UI_EN.setdefault("Esportare in PDF non funziona dentro VS Code: usa l'app Studiolo",
                          "PDF export does not work inside VS Code: use the Studiolo app")

# file che conviene aprire nell'editor invece che con l'app predefinita del sistema
TEXT_SUFFIXES = {
    ".txt", ".md", ".markdown", ".rst", ".csv", ".tsv", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".conf", ".log", ".xml", ".html", ".htm", ".css", ".scss", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".py",
    ".ipynb", ".c", ".h", ".cc", ".cpp", ".cxx", ".hpp", ".hh", ".java", ".kt", ".rs", ".go", ".rb", ".php", ".sh",
    ".bash", ".zsh", ".fish", ".ps1", ".bat", ".lua", ".jl", ".r", ".m", ".tex", ".bib", ".sql", ".svg", ".f90",
    ".f", ".cs", ".swift", ".dart", ".vue", ".svelte", ".mk", ".cmake", ".gitignore", ".env",
}


class VSCodeStudio(studiolo.Studio):
    def __init__(self):
        super().__init__()
        self._out_lock = threading.Lock()
        self._dialogs = {}       # id -> callback(percorso | None)
        self._next_id = 0

    def _write(self, obj):
        line = json.dumps(obj, ensure_ascii=True)
        with self._out_lock:
            try:
                _proto.write(line + "\n")
                _proto.flush()
            except (BrokenPipeError, ValueError, OSError):
                pass     # VS Code chiuso: si esce leggendo stdin

    # ---------- servizi per studiolo.Studio ----------
    def _post_js(self, js):
        self._write({"t": "js", "js": js})

    def open_uri(self, uri):
        if uri.startswith("file:"):
            from urllib.parse import unquote, urlparse
            u = urlparse(uri)
            path = Path(unquote(u.path))
            if path.is_file() and (path.suffix.lower() in TEXT_SUFFIXES or path.name in TEXT_SUFFIXES):
                self._write({"t": "open_editor", "path": str(path)})
                return
        super().open_uri(uri)

    def trash(self, path):
        r = subprocess.run(["gio", "trash", str(path)], capture_output=True, text=True)
        if r.returncode != 0:
            super().trash(path)

    def downloads_dir(self):
        try:
            d = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=5).stdout.strip()
            if d and Path(d).is_dir():
                return Path(d)
        except (OSError, subprocess.SubprocessError):
            pass
        return super().downloads_dir()

    def _ask(self, kind, done, **kw):
        self._next_id += 1
        self._dialogs[self._next_id] = done
        self._write({"t": "dialog", "id": self._next_id, "kind": kind, **kw})

    def ask_folder(self, title, start, done):
        self._ask("folder", lambda p: p and done(Path(p)), title=title, start=str(start or ""))

    def ask_open(self, title, start, kinds, done):
        self._ask("open", lambda p: p and done(Path(p)), title=title, start=str(start or ""), filters=kinds)

    def ask_save(self, name, done, cancel=False):
        def fin(p):
            if p:
                done(Path(p))
            elif cancel:
                done(None)
        self._ask("save", fin, start=str(self.downloads_dir() / name))

    def export_pdf_to(self, path):
        # la pagina dentro VS Code non si può stampare su file: lo fa l'app Studiolo
        self.send("print_done")
        self.send("toast", text=self.ui("Esportare in PDF non funziona dentro VS Code: usa l'app Studiolo"))

    def do_export_pdf(self, msg):
        self.export_pdf_to(None)

    def do_init(self, msg):
        # l'indice degli appunti lo aggiorna l'app: qui all'avvio no. Ricaricare il modello degli embedding a ogni
        # scheda aperta compete per la scheda video con gemma (e può far fallire il suo caricamento)
        self._starting = True
        try:
            super().do_init(msg)
        finally:
            self._starting = False

    def do_notes_reindex(self, msg):
        if getattr(self, "_starting", False):
            return
        super().do_notes_reindex(msg)

    # ---------- messaggi da VS Code ----------
    def serve(self):
        """Legge stdin finché VS Code resta aperto. I messaggi della pagina passano uno alla volta da un thread
        apposta, come nella finestra GTK (i lavori lunghi partono in thread propri)."""
        work = queue.Queue()

        def worker():
            while True:
                item = work.get()
                if item is None:
                    return
                self.handle_message(item)
        threading.Thread(target=worker, daemon=True).start()
        self._write({"t": "ready"})
        for line in sys.stdin:
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            t = msg.get("t")
            if t == "msg":
                work.put(str(msg.get("s", "")))
            elif t == "reply":
                done = self._dialogs.pop(msg.get("id"), None)
                if done:
                    p = msg.get("path")
                    threading.Thread(target=done, args=(p,), daemon=True).start()
        work.put(None)
        self.shutdown()


def run():
    studiolo.CHATS.mkdir(parents=True, exist_ok=True)
    studiolo.migrate_chat_files()
    app = VSCodeStudio()
    try:
        app.serve()
    except KeyboardInterrupt:
        app.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(run())
