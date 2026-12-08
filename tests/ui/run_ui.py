"""Prove dell'interfaccia: ogni file .js qui accanto gira dentro web/index.html in una WebView MAI mostrata
(niente finestre che rubano il focus). Ogni prova restituisce un elenco di righe "ok ..." o "FAIL ...".
Uso: python3 tests/ui/run_ui.py [nome.js ...]"""
import sys
from pathlib import Path

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("WebKit", "6.0")
from gi.repository import GLib, Gtk, WebKit  # noqa: E402

HERE = Path(__file__).resolve().parent
INDEX = HERE.parent.parent / "web" / "index.html"
PRELUDE = """
const __out = [];
const ok = (cond, what) => __out.push((cond ? "ok   " : "FAIL ") + what);
let sent = [];
// il riferimento tenuto in window evita che WebKit ricrei l'oggetto (perdendo la sostituzione) dopo una raccolta della memoria
const hook = () => { window.__bridge = window.webkit.messageHandlers.bridge; window.__bridge.postMessage = (x) => sent.push(typeof x === "string" ? JSON.parse(x) : x); };
hook();
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
fromBackend({ kind: "settings", settings: { model: "gemma4:26b", mode: "generale", agents: {}, num_ctx: 40960 } });
await wait(30); hook();
"""


def run(js_file):
    lang = "en" if js_file.name.startswith("en_") else "it"   # en_*.js: interfaccia in inglese
    body = PRELUDE.replace("num_ctx: 40960", f"num_ctx: 40960, ui_lang: '{lang}'") + js_file.read_text() + "\nreturn __out.join('\\n');"
    ucm = WebKit.UserContentManager()
    ucm.register_script_message_handler("bridge", None)
    v = WebKit.WebView(user_content_manager=ucm)
    win = Gtk.Window()
    win.set_child(v)          # mai mostrata
    loop = GLib.MainLoop()
    res = {"text": "FAIL timeout"}

    def finish(view, r):
        try:
            res["text"] = view.call_async_javascript_function_finish(r).to_string()
        except Exception as e:
            res["text"] = f"FAIL errore JavaScript: {e}"
        loop.quit()

    def loaded(view, ev):
        if ev == WebKit.LoadEvent.FINISHED:
            GLib.timeout_add(600, lambda: (view.call_async_javascript_function(body, -1, None, None, None, None, finish), False)[1])
    v.connect("load-changed", loaded)
    v.load_uri(INDEX.as_uri() + "?lang=" + lang)
    GLib.timeout_add_seconds(30, loop.quit)
    loop.run()
    return res["text"]


def main():
    Gtk.init()
    files = [HERE / a for a in sys.argv[1:]] or sorted(HERE.glob("*.js"))
    failed = 0
    for f in files:
        out = run(f)
        bad = [l for l in out.splitlines() if not l.startswith("ok")]
        failed += len(bad)
        print(f"{f.name}: {len(out.splitlines()) - len(bad)} ok" + (f", {len(bad)} FAIL" if bad else ""))
        for l in bad:
            print("   ", l)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
