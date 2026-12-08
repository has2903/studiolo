"""Prova su GitHub: scarica il programma per le immagini adatto al sistema (senza i modelli) e lo avvia con --help."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import imagegen  # noqa: E402

imagegen.install(lambda *a: None, models=False)
print(imagegen.SD_CLI, sorted(p.name for p in imagegen.BIN.iterdir()))
r = subprocess.run([str(imagegen.SD_CLI), "--help"], capture_output=True, text=True, timeout=60)
out = r.stdout + r.stderr
print(r.returncode, out[:600])
sys.exit(0 if "usage" in out.lower() else "sd-cli non parte")
