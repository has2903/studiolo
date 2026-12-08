"""La finestra su Linux: GTK4 + libadwaita + WebKitGTK. La logica è tutta in studiolo.Studio."""
import json
import sys
from pathlib import Path

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("WebKit", "6.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk, WebKit  # noqa: E402

import studiolo  # noqa: E402


class Window(studiolo.Studio, Adw.ApplicationWindow):
    def __init__(self, app):
        Adw.ApplicationWindow.__init__(self, application=app, title="Studiolo")
        studiolo.Studio.__init__(self)
        self.set_default_size(1200, 850)
        manager = WebKit.UserContentManager()
        manager.register_script_message_handler("bridge", None)
        manager.connect("script-message-received::bridge", lambda m, v: self.handle_message(v.to_string()))
        self.view = WebKit.WebView(user_content_manager=manager)
        ws = self.view.get_settings()
        ws.set_enable_developer_extras(True)
        ws.set_allow_file_access_from_file_urls(True)
        ws.set_javascript_can_access_clipboard(True)
        self.view.connect("decide-policy", self.on_policy)
        # il pizzico sul touchpad non ingrandisce tutta la pagina (come un browser): lo prendiamo prima di WebKit
        # e lo giriamo alla pagina, che ingrandisce solo il testo della chat
        pinch = Gtk.GestureZoom()
        pinch.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        pinch.connect("begin", lambda g, seq: (g.set_state(Gtk.EventSequenceState.CLAIMED), self._pinch("begin", 1)))
        pinch.connect("scale-changed", lambda g, sc: self._pinch("change", sc))
        pinch.connect("end", lambda g, seq: self._pinch("end", None))
        self.view.add_controller(pinch)
        self.view.load_uri(self.index_uri())
        # barra della finestra con i pulsanti chiudi / riduci / ingrandisci
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title="Studiolo"))
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.set_content(self.view)
        self.view.set_vexpand(True)
        self.set_content(toolbar)
        self.connect("close-request", lambda *_: (self.shutdown(), False)[1])

    def _pinch(self, phase, scale):
        # a fine gesto vale l'ultima scala vista (GestureZoom a quel punto riporta 1)
        if scale is None:
            scale = getattr(self, "_pinch_last", 1)
        self._pinch_last = scale
        self._eval(f"window.pinchZoom && pinchZoom({json.dumps(phase)}, {float(scale or 1)})")

    # ---------- servizi per studiolo.Studio ----------
    def _post_js(self, js):
        GLib.idle_add(self._eval, js)

    def _eval(self, js):
        self.view.evaluate_javascript(js, -1, None, None, None, None, None)
        return False

    def on_policy(self, view, decision, dtype):
        if dtype == WebKit.PolicyDecisionType.NAVIGATION_ACTION:
            uri = decision.get_navigation_action().get_request().get_uri()
            if not self.is_internal(uri):  # link web e file degli appunti: app predefinita
                self.open_uri(uri)
                decision.ignore()
                return True
        return False

    def open_uri(self, uri):
        Gio.AppInfo.launch_default_for_uri(uri, None)

    def trash(self, path):
        Gio.File.new_for_path(str(path)).trash(None)

    def downloads_dir(self):
        return Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or Path.home())

    def ask_folder(self, title, start, done):
        dialog = Gtk.FileDialog(title=title)
        if start and Path(start).is_dir():
            dialog.set_initial_folder(Gio.File.new_for_path(str(start)))

        def fin(d, res):
            try:
                f = d.select_folder_finish(res)
            except GLib.Error:
                return
            done(Path(f.get_path()))
        dialog.select_folder(self, None, fin)

    def ask_open(self, title, start, kinds, done):
        dialog = Gtk.FileDialog(title=title)
        store = Gio.ListStore.new(Gtk.FileFilter)
        for name, exts in kinds.items():
            flt = Gtk.FileFilter()
            flt.set_name(name)
            for e in exts:
                flt.add_suffix(e)
            store.append(flt)
        dialog.set_filters(store)
        if start and Path(start).is_dir():
            dialog.set_initial_folder(Gio.File.new_for_path(str(start)))

        def fin(d, res):
            try:
                f = d.open_finish(res)
            except GLib.Error:
                return
            done(Path(f.get_path()))
        dialog.open(self, None, fin)

    def ask_save(self, name, done, cancel=False):
        dialog = Gtk.FileDialog(initial_name=name)

        def fin(d, res):
            try:
                f = d.save_finish(res)
            except GLib.Error:
                if cancel:
                    done(None)
                return
            done(Path(f.get_path()))
        dialog.save(self, None, fin)

    @staticmethod
    def _file_printer():
        """La stampante virtuale "Stampa su file" (il nome dipende dalla lingua)."""
        found = []

        def each(printer, *_):
            if printer.is_virtual() and printer.accepts_pdf():
                found.append(printer.get_name())
                return True
            return False
        Gtk.enumerate_printers(each, None, True)
        return found[0] if found else "Print to File"

    def export_pdf_to(self, path):
        ps = Gtk.PrintSettings()
        ps.set_printer(self._file_printer())
        ps.set(Gtk.PRINT_SETTINGS_OUTPUT_FILE_FORMAT, "pdf")
        ps.set(Gtk.PRINT_SETTINGS_OUTPUT_URI, Path(path).as_uri())
        setup = Gtk.PageSetup()
        setup.set_paper_size(Gtk.PaperSize.new(Gtk.PAPER_NAME_A4))
        op = WebKit.PrintOperation.new(self.view)
        op.set_print_settings(ps)
        op.set_page_setup(setup)
        failed = []

        def on_failed(o, e):
            failed.append(e)
            self.send("error", text=f"Esportazione PDF: {e}")

        def finished(*_):
            self.send("print_done")
            if not failed:
                self.send("toast", text=f"PDF salvato: {path}")
        op.connect("failed", on_failed)
        op.connect("finished", finished)
        op.print_()


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=studiolo.APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.win = None

    def do_activate(self):
        if not self.win:
            self.win = Window(self)
        self.win.present()

    def do_shutdown(self):
        if self.win:
            self.win.shutdown()
        Adw.Application.do_shutdown(self)


def run(argv=None):
    return App().run(argv if argv is not None else sys.argv)
