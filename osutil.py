"""Differenze tra sistemi operativi in un posto solo: processi con i loro figli, cartelle, eseguibili."""
import os
import signal
import subprocess
import sys

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"
LINUX = sys.platform.startswith("linux")
EXE = ".exe" if WINDOWS else ""


def group_kwargs():
    """Argomenti per Popen: il processo e i suoi figli in un gruppo a parte, da chiudere tutti insieme."""
    if WINDOWS:
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    return {"start_new_session": True}


def popen_group(argv, **kw):
    return subprocess.Popen(argv, **group_kwargs(), **kw)


def kill_tree(pid, hard=False):
    """Chiude un processo avviato con popen_group e tutti i suoi figli. hard: senza dargli tempo."""
    try:
        if WINDOWS:
            subprocess.run(["taskkill", "/T", *(["/F"] if hard else ["/F"]), "/PID", str(pid)],
                           capture_output=True, timeout=15)
        else:
            os.killpg(pid, signal.SIGKILL if hard else signal.SIGTERM)
    except Exception:
        pass


def kill_pid(pid):
    """Un processo qualsiasi (con il suo gruppo se ne è il capo)."""
    try:
        if WINDOWS:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, timeout=15)
        elif os.getpgid(pid) == pid:
            os.killpg(pid, signal.SIGTERM)
        else:
            os.kill(pid, signal.SIGTERM)
    except Exception:
        pass
