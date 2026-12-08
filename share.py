"""⤴ Condividi l'app: un archivio .tar.gz con solo quello che serve, senza i dati personali.

Dentro: il programma (*.py, web/, icona, lanciatore, README, installa.sh, configurazione di SearXNG) e i programmi
per le immagini (imagegen/bin). Fuori: data/ (chat, ricordi, impostazioni con le chiavi), i modelli (si scaricano
con installa.sh o dall'app), cache e file temporanei.
"""
import io
import re
import secrets
import tarfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKIP_DIRS = {"data", "__pycache__", ".git", "models"}   # "models": imagegen/models (6 GB)
SKIP_SUFFIX = (".pyc", ".tmp", ".part", ".log", ".annullato")
SKIP_NAMES = ("docs-screenshot-", "logo-anteprima")   # immagini fatte con le tue chat e i tuoi appunti


def _files():
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]) or (p.is_dir() and rel.name in SKIP_DIRS):
            continue
        if p.is_file() and not p.name.endswith(SKIP_SUFFIX) and not p.name.startswith((".",) + SKIP_NAMES):
            yield p, rel


def make_package(dest_dir: Path, progress=None):
    dest_dir.mkdir(parents=True, exist_ok=True)
    out = dest_dir / f"ChatLocale-{time.strftime('%Y-%m-%d')}.tar.gz"
    files = list(_files())
    total = sum(p.stat().st_size for p, _ in files)
    done = 0
    tmp = out.with_suffix(".part")
    with tarfile.open(tmp, "w:gz", compresslevel=6) as tar:
        for p, rel in files:
            info = tar.gettarinfo(str(p), arcname=str(Path("ChatLocale") / rel))
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            if rel.as_posix() == "installa.sh" or rel.parts[0] == "imagegen" and rel.parts[1:2] == ("bin",) and p.stat().st_mode & 0o111:
                info.mode = 0o755
            data = p.read_bytes()
            if rel.as_posix() == "searxng/settings.yml":
                # la chiave segreta di SearXNG è tua: nell'archivio ne va una nuova
                data = re.sub(rb'secret_key: "[^"]*"', b'secret_key: "' + secrets.token_hex(32).encode() + b'"', data)
            if p.suffix in (".md", ".desktop"):
                data = data.replace(str(Path.home()).encode(), b"~")   # niente percorsi personali
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
            done += info.size
            if progress:
                progress(done, total)
    tmp.rename(out)
    return out, len(files), out.stat().st_size
