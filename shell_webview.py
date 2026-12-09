"""La finestra con pywebview: Windows (WebView2), macOS (WebKit) e Linux senza GTK4.
La logica è tutta in studiolo.Studio; qui solo la finestra, i dialoghi e il ponte con la pagina."""
import json
import os
import sys
import threading
from pathlib import Path

import webview

import studiolo


class Api:
    """Quello che la pagina può chiamare: window.pywebview.api.post(testo JSON)."""

    def __init__(self, app):
        self._app = app

    def post(self, text):
        # ogni chiamata arriva già in un thread suo: i comandi lunghi non bloccano la finestra
        self._app.handle_message(text)


class WebviewStudio(studiolo.Studio):
    def __init__(self):
        super().__init__()
        self.window = None

    def index_uri(self):
        # senza "?lang=…": pywebview su Windows lo codifica come parte del nome del file (%3F) e non trova la pagina.
        # La lingua passa da localStorage (vedi sync_lang)
        return (studiolo.WEB / "index.html").as_uri()

    def sync_lang(self):
        lang = json.dumps(str(self.settings.get("ui_lang") or "it"))
        self._post_js(f"if (!new URLSearchParams(location.search).get('lang') && (localStorage.getItem('lang') || 'it') !== {lang})"
                      f" {{ localStorage.setItem('lang', {lang}); location.reload(); }}")

    # ---------- servizi per studiolo.Studio ----------
    def _post_js(self, js):
        if self.window:
            try:
                self.window.run_js(js + "\n;null")   # nessun valore da riportare indietro
            except Exception:
                pass   # finestra in chiusura

    def _dialog(self, kind, **kw):
        try:
            r = self.window.create_file_dialog(kind, **kw)
        except Exception as e:
            self.send("toast", text=str(e))
            return None
        if not r:
            return None
        return Path(r[0] if isinstance(r, (list, tuple)) else r)

    def window_hidden(self, hidden):
        if self.window:
            try:
                self.window.minimize() if hidden else self.window.restore()
            except Exception:  # noqa: BLE001 — se la finestra non si riduce, la cattura la include
                pass

    def _bg(self, fn):
        threading.Thread(target=fn, daemon=True).start()

    def ask_folder(self, title, start, done):
        def go():
            p = self._dialog(webview.FileDialog.FOLDER, directory=str(start or ""))
            if p:
                done(p)
        self._bg(go)

    def ask_open(self, title, start, kinds, done):
        types = tuple(f"{name} ({';'.join('*.' + e for e in exts)})" for name, exts in kinds.items())

        def go():
            p = self._dialog(webview.FileDialog.OPEN, directory=str(start or ""), file_types=types)
            if p:
                done(p)
        self._bg(go)

    def ask_save(self, name, done, cancel=False):
        def go():
            p = self._dialog(webview.FileDialog.SAVE, directory=str(self.downloads_dir()), save_filename=name)
            if p:
                done(p)
            elif cancel:
                done(None)
        self._bg(go)

    def do_export_pdf(self, msg):
        # nessuna stampa diretta su file qui: si apre la stampa del sistema, che ha "Salva come PDF"
        self._post_js("window.print()")
        self.send("print_done")


def smoke(app, out):
    """STUDIOLO_SMOKE=file: prova automatica (GitHub Actions su Windows e macOS). Apre la finestra, controlla che
    la pagina e il programma si parlino nei due sensi, scrive il risultato e chiude."""
    import json
    import time
    res = {"init": False}
    orig = app.handle_message

    def handle(text):
        if '"op":"init"' in text.replace(" ", ""):
            res["init"] = True        # pagina → programma
        orig(text)
    app.handle_message = handle
    for _ in range(120):
        if res["init"]:
            break
        time.sleep(0.5)
    time.sleep(2)
    try:
        app.send("toast", text="smoke")
        time.sleep(1)
        res["where"] = app.window.evaluate_js(
            "JSON.stringify({href: location.href, ready: document.readyState, title: document.title,"
            " body: (document.body ? document.body.innerText : '').slice(0, 300)})")
        res["page"] = app.window.evaluate_js(
            "JSON.stringify({input: !!document.querySelector('#input'), backend: typeof fromBackend,"
            " models: document.querySelectorAll('#model-select option').length,"
            " lang: document.documentElement.lang, toast: document.querySelector('#toast')?.textContent === 'smoke'})")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
    Path(out).write_text(json.dumps(res))
    app.window.destroy()


def run():
    app = WebviewStudio()
    app.window = webview.create_window("Studiolo", app.index_uri(), js_api=Api(app), width=1200, height=850,
                                       min_size=(640, 480), text_select=True)
    app.window.events.closed += lambda: app.shutdown()
    app.window.events.loaded += app.sync_lang
    store = studiolo.DATA / "webview"
    store.mkdir(parents=True, exist_ok=True)
    # private_mode=False: la pagina ricorda lingua e preferenze tra un avvio e l'altro
    out = os.environ.get("STUDIOLO_SMOKE")
    webview.start(smoke if out else None, (app, out) if out else None,
                  private_mode=False, storage_path=str(store), debug="--debug" in sys.argv)
    return 0
