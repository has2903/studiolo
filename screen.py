"""Leggere lo schermo: una cattura che l'utente sceglie e che diventa un'immagine allegata (gemma la vede).

- Linux, Wayland o X11 con GNOME/KDE: il portale di sistema (org.freedesktop.portal.Screenshot) con la scelta
  interattiva: l'utente sceglie schermo, finestra o area, e il sistema chiede il permesso. Nessun programma in più.
- Linux senza portale: `import` (ImageMagick) o `grim`, schermo intero.
- macOS: `screencapture -i` (selezione con il mouse, Spazio per una finestra).
- Windows: PowerShell con System.Drawing, schermo intero (la finestra di Studiolo si riduce prima).

capture() blocca finché l'utente non ha scelto: va chiamata in un thread. Ritorna i byte PNG, None se annullata.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class ScreenError(Exception):
    pass


# il portale risponde con un segnale su un oggetto che dipende dal nostro nome sul bus: ci si iscrive prima di
# chiamare, con un GLib.MainLoop proprio (in un processo a parte, per non toccare il ciclo della finestra)
PORTAL_SCRIPT = r'''
import sys, urllib.parse, urllib.request
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
token = "studiolo%d" % (GLib.get_monotonic_time() % 1000000)
sender = bus.get_unique_name()[1:].replace(".", "_")
path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"
loop, out = GLib.MainLoop(), {}
def on_response(conn, snd, obj, iface, sig, params):
    code, res = params.unpack()
    out["code"], out["uri"] = code, res.get("uri", "")
    loop.quit()
bus.signal_subscribe("org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request", "Response", path,
                     None, Gio.DBusSignalFlags.NO_MATCH_RULE, on_response)
opts = {"handle_token": GLib.Variant("s", token), "interactive": GLib.Variant("b", True)}
bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal.Screenshot",
              "Screenshot", GLib.Variant("(sa{sv})", ("", opts)), None, Gio.DBusCallFlags.NONE, -1, None)
GLib.timeout_add_seconds(300, loop.quit)
loop.run()
if out.get("code") == 0 and out.get("uri"):
    print(urllib.parse.unquote(urllib.parse.urlparse(out["uri"]).path))
elif "code" in out:
    print("CANCELLED")
'''

WIN_SCRIPT = r'''
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)
$bmp.Save($args[0], [System.Drawing.Imaging.ImageFormat]::Png)
'''


def _linux(out, run):
    if os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        py = "/usr/bin/python3" if Path("/usr/bin/python3").exists() else sys.executable
        try:
            r = run([py, "-c", PORTAL_SCRIPT], capture_output=True, text=True, timeout=330)
            line = (r.stdout.strip().splitlines() or [""])[-1]
            if line == "CANCELLED":
                return None
            if line and Path(line).is_file():
                data = Path(line).read_bytes()
                try:
                    Path(line).unlink()      # GNOME la salva in Immagini: era solo per gemma
                except OSError:
                    pass
                return data
        except (OSError, subprocess.TimeoutExpired):
            pass
    for argv in (["grim", str(out)], ["import", "-window", "root", str(out)]):
        if shutil.which(argv[0]) and (argv[0] != "grim" or os.environ.get("WAYLAND_DISPLAY")):
            if run(argv, capture_output=True, timeout=30).returncode == 0 and out.exists():
                return out.read_bytes()
    raise ScreenError("nessun modo di catturare lo schermo (serve xdg-desktop-portal, grim o ImageMagick)")


def capture(run=subprocess.run, platform=sys.platform):
    with tempfile.TemporaryDirectory(prefix="studiolo-screen-") as tmp:
        out = Path(tmp) / "schermo.png"
        if platform == "darwin":
            r = run(["screencapture", "-i", "-x", str(out)], capture_output=True, timeout=300)
            if r.returncode == 0 and out.exists():
                return out.read_bytes()
            return None                                   # Esc: nessun file
        if platform == "win32":
            r = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", WIN_SCRIPT, str(out)],
                    capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0 and out.exists():
                return out.read_bytes()
            raise ScreenError((r.stderr or b"").decode(errors="replace").strip()[-300:] or "cattura non riuscita")
        return _linux(out, run)
