"""Prova di avvio (GitHub Actions): apre l'app con STUDIOLO_SMOKE, aspetta che scriva il risultato e lo controlla.
Uso: python packaging/smoke.py <comando...>"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

out = Path(tempfile.gettempdir()) / "studiolo-smoke.json"
out.unlink(missing_ok=True)
env = dict(os.environ, STUDIOLO_SMOKE=str(out), STUDIOLO_SHELL="webview")
try:
    subprocess.run(sys.argv[1:], env=env, timeout=240)
except subprocess.TimeoutExpired:
    print("l'app non si è chiusa da sola entro 4 minuti")
if not out.exists():
    sys.exit("nessun risultato: la finestra non si è aperta o la pagina non ha parlato con il programma")
r = json.loads(out.read_text())
print(json.dumps(r, indent=1))
page = json.loads(r.get("page") or "{}")
ok = r.get("init") and page.get("input") and page.get("backend") == "function" and page.get("toast")
sys.exit(0 if ok else "la prova di avvio non è passata")
