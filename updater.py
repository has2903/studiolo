"""Aggiornamenti: all'avvio si chiede a GitHub l'ultima release; se è più nuova, l'app lo dice e si aggiorna su richiesta.

- Windows (app impacchettata): scarica Studiolo-windows.zip, lo apre in una cartella temporanea; dopo la chiusura
  uno script staccato copia i file nuovi sopra la cartella del programma e riapre Studiolo.
- macOS: scarica il .dmg giusto (Apple o Intel), copia Studiolo.app a parte; dopo la chiusura lo mette al posto del
  vecchio e lo riapre.
- Da sorgente con git: «git pull --ff-only» (solo se non ci sono modifiche locali), poi si riapre.
- Da sorgente senza git (ZIP del codice): scarica il codice della release e lo copia sopra, senza toccare data/.
Le chat e i modelli non stanno nella cartella del programma (da sorgente: data/, che non si tocca).
"""
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from version import VERSION

REPO = "has2903/studiolo"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"


def parse(v):
    """'v0.10.2' -> (0, 10, 2); le parti non numeriche contano 0."""
    out = []
    for p in str(v).lstrip("vV").split("-")[0].split("."):
        out.append(int(p) if p.isdigit() else 0)
    return tuple(out + [0] * (3 - len(out)))


def newer(latest, current=VERSION):
    return parse(latest) > parse(current)


def asset_name():
    if WINDOWS:
        return "Studiolo-windows.zip"
    if MAC:
        return "Studiolo-macos-apple.dmg" if platform.machine().lower() in ("arm64", "aarch64") else "Studiolo-macos-intel.dmg"
    return None


def method(root, frozen):
    """Come si aggiorna questa copia: 'zip', 'dmg', 'git', 'source' oppure '' (non si può da qui)."""
    if frozen:
        return "zip" if WINDOWS else "dmg" if MAC else ""
    return "git" if (Path(root) / ".git").exists() and shutil.which("git") else "source"


def _get(url, timeout=8):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "Studiolo-updater"})
    return urllib.request.urlopen(req, timeout=timeout)


def check(root, frozen, fetch=None):
    """None se non c'è niente di nuovo, altrimenti {version, notes, url, download, size, method}."""
    with (fetch or _get)(API) as r:
        rel = json.loads(r.read())
    tag = rel.get("tag_name") or ""
    if not tag or rel.get("draft") or rel.get("prerelease") or not newer(tag):
        return None
    how = method(root, frozen)
    dl, size = "", 0
    if how in ("zip", "dmg"):
        a = next((a for a in rel.get("assets") or [] if a.get("name") == asset_name()), None)
        if not a:
            how = ""                         # la release non ha ancora il pacchetto per questo sistema
        else:
            dl, size = a["browser_download_url"], a.get("size") or 0
    elif how == "source":
        dl = rel.get("zipball_url") or ""
    return {"version": tag.lstrip("vV"), "notes": (rel.get("body") or "")[:3000], "url": rel.get("html_url") or "",
            "download": dl, "size": size, "method": how}


def download(url, dest, progress, should_stop):
    with _get(url, timeout=30) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            if should_stop():
                raise InterruptedError("annullato")
            b = r.read(1 << 18)
            if not b:
                break
            f.write(b)
            done += len(b)
            progress(done, total)


def program_dir():
    exe = Path(sys.executable).resolve()
    if MAC and ".app/" in str(exe):
        return next(p for p in exe.parents if p.suffix == ".app")
    return exe.parent


def relaunch_cmd(root, frozen):
    if frozen:
        if MAC:
            return ["open", "-n", str(program_dir())]
        return [str(Path(sys.executable).resolve())]
    return [sys.executable, str(Path(root) / "studiolo.py")]


def _q(p):
    return "'" + str(p).replace("'", "'\\''") + "'"


def _spawn_after_exit(body_lines, pid, name):
    """Script staccato: aspetta che l'app (pid) si chiuda, poi esegue body_lines."""
    tmp = Path(tempfile.gettempdir())
    if WINDOWS:
        lines = ["@echo off", ":wait", f'tasklist /FI "PID eq {pid}" | find "{pid}" >nul && (timeout /t 1 >nul & goto wait)']
        script = tmp / f"{name}.cmd"
        script.write_text("\r\n".join(lines + body_lines + ['del "%~f0"']), encoding="utf-8")
        subprocess.Popen(["cmd", "/c", str(script)], creationflags=0x00000008 | 0x00000200 | 0x08000000, close_fds=True)
    else:
        lines = ["#!/bin/sh", f"while kill -0 {pid} 2>/dev/null; do sleep 1; done"]
        script = tmp / f"{name}.sh"
        script.write_text("\n".join(lines + body_lines + ['rm -f "$0"']) + "\n")
        script.chmod(0o755)
        subprocess.Popen(["/bin/sh", str(script)], start_new_session=True, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return script


def prepare(info, root, frozen, progress, should_stop, pid=None):
    """Scarica e prepara l'aggiornamento; poi l'app deve chiudersi: lo script lo completa e riapre Studiolo.
    Per git e per il codice sorgente i file si aggiornano subito e lo script si limita a riaprire."""
    pid = pid or os.getpid()
    how = info["method"]
    work = Path(tempfile.mkdtemp(prefix="studiolo-update-"))
    again = relaunch_cmd(root, frozen)
    if how == "git":
        progress(0, 0)
        st = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
                            capture_output=True, text=True, timeout=30)
        if st.stdout.strip():
            raise RuntimeError("ci sono modifiche locali nel codice: aggiorna a mano con git")
        r = subprocess.run(["git", "-C", str(root), "pull", "--ff-only"], capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip()[-300:] or "git pull non riuscito")
        body = []
    elif how == "source":
        z = work / "src.zip"
        download(info["download"], z, progress, should_stop)
        with zipfile.ZipFile(z) as zf:
            zf.extractall(work / "src")
        top = next((work / "src").iterdir())
        for p in top.rglob("*"):
            rel = p.relative_to(top)
            if rel.parts and rel.parts[0] in ("data", ".git"):
                continue
            dest = Path(root) / rel
            if p.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dest)
        shutil.rmtree(work, ignore_errors=True)
        body = []
    elif how == "zip":
        z = work / "Studiolo-windows.zip"
        download(info["download"], z, progress, should_stop)
        with zipfile.ZipFile(z) as zf:
            zf.extractall(work / "new")
        exe = next((work / "new").rglob("Studiolo.exe"), None)
        if not exe:
            raise RuntimeError("il pacchetto scaricato non contiene Studiolo.exe")
        dst = program_dir()
        body = [f'robocopy "{exe.parent}" "{dst}" /MIR /R:5 /W:1 /NFL /NDL /NJH /NJS /NP >nul',
                f'rmdir /s /q "{work}"']
    elif how == "dmg":
        d = work / "Studiolo.dmg"
        download(info["download"], d, progress, should_stop)
        mnt = work / "mnt"
        mnt.mkdir()
        subprocess.run(["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", str(mnt), str(d)],
                       check=True, capture_output=True, timeout=180)
        try:
            app = next(mnt.glob("*.app"), None)
            if not app:
                raise RuntimeError("il pacchetto scaricato non contiene Studiolo.app")
            subprocess.run(["ditto", str(app), str(work / "Studiolo.app")], check=True, capture_output=True, timeout=600)
        finally:
            subprocess.run(["hdiutil", "detach", str(mnt), "-force"], capture_output=True, timeout=60)
        dst = program_dir()
        body = [f"rm -rf {_q(dst)}", f"mv {_q(work / 'Studiolo.app')} {_q(dst)}",
                f"xattr -dr com.apple.quarantine {_q(dst)} 2>/dev/null", f"rm -rf {_q(work)}"]
    else:
        raise RuntimeError("questa copia non si aggiorna da qui: scarica la nuova versione dalla pagina delle release")
    if WINDOWS:
        body.append("start \"\" " + " ".join(f'"{a}"' for a in again))
    else:
        body.append(" ".join(_q(a) for a in again) + " >/dev/null 2>&1 &")
    return _spawn_after_exit(body, pid, "studiolo-update")
