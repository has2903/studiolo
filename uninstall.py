"""Disinstallare Studiolo dall'app: cosa c'è sul PC, quanto occupa, e cosa togliere.

Il programma e i suoi componenti (librerie Python, voci, estensione di VS Code, collegamento nel menu) si tolgono
sempre. Le chat, i modelli e il motore scaricato solo se li scegli. Il programma che sta girando si cancella dopo che
l'app si è chiusa, con un piccolo script staccato (Windows non lascia cancellare un .exe aperto).
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import datamgr
import models_mgr

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"


def program_dir(root: Path, frozen: bool) -> Path:
    """La cartella (o il pacchetto .app) da togliere per togliere il programma."""
    if frozen:
        exe = Path(sys.executable).resolve()
        if MAC and ".app/" in str(exe):
            return next(p for p in exe.parents if p.suffix == ".app")
        return exe.parent
    return Path(root).resolve()


def _voice_env():
    for n in ("studiolo-voice", "chatlocale-voice"):
        p = Path.home() / "micromamba" / "envs" / n
        if p.is_dir():
            return p
    return None


def inventory(root, data, settings, frozen, app_home=None):
    """Le parti di Studiolo su questo PC: [{key, label, desc, paths, size, default, fixed}].
    fixed: si toglie sempre con il programma; default: casella spuntata all'inizio."""
    root, data = Path(root), Path(data)
    home = Path(app_home or models_mgr.APP_HOME)
    prog = program_dir(root, frozen)
    git = (prog / ".git").exists()
    models = Path(settings.get("models_dir") or "")
    engine = home / "ollama"
    items = []

    def add(key, label, desc, paths, default=True, fixed=False, note=""):
        paths = [Path(p) for p in paths if p and Path(p).exists()]
        if not paths:
            return
        items.append({"key": key, "label": label, "desc": desc, "note": note, "paths": [str(p) for p in paths],
                      "size": sum(datamgr.size_of(p) for p in paths), "default": default, "fixed": fixed})

    # i dati prima del programma: da sorgente stanno dentro la cartella del programma
    add("data", "Chat, ricordi e impostazioni", "Le tue chat, gli allegati, i ricordi, le impostazioni e le chiavi.", [data])
    extras = [home / "pyenv", home / "piper", home / "vscode", _voice_env()]
    imagegen = (home if frozen else root) / "imagegen"
    add("extras", "Componenti aggiuntivi", "Librerie Python, voci per la lettura, ambiente della voce.", extras, fixed=True)
    add("images", "Modelli per le immagini", "Il programma che disegna e i suoi modelli.", [imagegen], default=False)
    if models.is_dir():
        mine = home in models.parents or models.parent == home
        add("models", "Modelli scaricati", "I modelli di linguaggio (gemma4 e gli altri) che hai scaricato.", [models], default=False,
            note="" if mine else "È la cartella dei modelli di Ollama: li perde anche il programma Ollama.")
    add("engine", "Motore scaricato da Studiolo", "Il motore Ollama che Studiolo ha scaricato per sé.", [engine], default=False)
    if sys.platform.startswith("linux"):
        add("menu", "Collegamento nel menu", "L'icona di Studiolo tra le applicazioni.",
            [Path.home() / ".local/share/applications/io.github.has2903.Studiolo.desktop",
             Path.home() / ".local/share/applications/it.omenspace.ChatLocale.desktop"], fixed=True)
    add("program", "Il programma", str(prog), [prog], default=not git, fixed=not git,
        note="È una copia di sviluppo (git): spunta solo se vuoi cancellare anche il codice." if git else "")
    # parti che stanno dentro la cartella del programma (da sorgente: dati e immagini): non contano due volte
    pr = next((i for i in items if i["key"] == "program"), None)
    if pr:
        for it in items:
            if it is not pr and any(prog in Path(x).resolve().parents for x in it["paths"]):
                it["inside_program"] = True
                pr["size"] -= it["size"]
    return items


def _rm(p: Path):
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p, ignore_errors=True)
    else:
        try:
            p.unlink()
        except OSError:
            pass


def remove_now(items, keys, keep=()):
    """Cancella subito le parti scelte, tranne quelle in keep (il programma che gira, si cancella dopo)."""
    done = []
    for it in items:
        if it["key"] in keys and it["key"] not in keep:
            for p in it["paths"]:
                _rm(Path(p))
            done.append(it["key"])
    return done


def remove_after_exit(paths, pid=None, also_empty=()):
    """Script staccato che aspetta la chiusura dell'app (pid) e poi cancella paths; toglie le cartelle in also_empty
    se sono rimaste vuote. Ritorna il percorso dello script."""
    pid = pid or os.getpid()
    tmp = Path(tempfile.gettempdir())
    if WINDOWS:
        lines = ["@echo off", f":wait", f'tasklist /FI "PID eq {pid}" | find "{pid}" >nul && (timeout /t 1 >nul & goto wait)']
        lines += [f'rmdir /s /q "{p}" 2>nul & del /f /q "{p}" 2>nul' for p in paths]
        lines += [f'rmdir "{p}" 2>nul' for p in also_empty]
        lines += ['del "%~f0"']
        script = tmp / "studiolo-uninstall.cmd"
        script.write_text("\r\n".join(lines), encoding="utf-8")
        subprocess.Popen(["cmd", "/c", str(script)], creationflags=0x00000008 | 0x00000200 | 0x08000000,  # staccato, nuovo gruppo, senza finestra
                         close_fds=True)
    else:
        q = lambda p: "'" + str(p).replace("'", "'\\''") + "'"
        lines = ["#!/bin/sh", f"while kill -0 {pid} 2>/dev/null; do sleep 1; done"]
        lines += [f"rm -rf {q(p)}" for p in paths]
        lines += [f"rmdir {q(p)} 2>/dev/null" for p in also_empty]
        lines += ['rm -f "$0"']
        script = tmp / "studiolo-uninstall.sh"
        script.write_text("\n".join(lines) + "\n")
        script.chmod(0o755)
        subprocess.Popen(["/bin/sh", str(script)], start_new_session=True, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return script
