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


def pids_on_port(port):
    """I processi in ascolto su una porta TCP del PC (Windows: netstat; macOS e Linux: lsof, o /proc su Linux)."""
    port = int(port)
    pids = set()
    try:
        if WINDOWS:
            out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, timeout=15,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 5 and parts[3].upper() == "LISTENING" and parts[1].rsplit(":", 1)[-1] == str(port):
                    pids.add(int(parts[4]))
        else:
            out = subprocess.run(["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"], capture_output=True, text=True,
                                 timeout=15).stdout
            pids.update(int(x) for x in out.split() if x.isdigit())
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    pids.discard(0)
    return sorted(pids)
