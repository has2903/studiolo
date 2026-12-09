"""Librerie Python per run_python: calcoli (numpy, scipy, sympy), dati (pandas, openpyxl, odfpy),
documenti (python-docx, python-pptx, pypdf) e grafici (matplotlib).

Si installano nell'interprete scelto nelle Impostazioni se è un ambiente (venv o conda); se è il Python di sistema,
che non va toccato, l'app crea il suo ambiente in APP_HOME/pyenv (con accesso alle librerie già presenti) e lo usa.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import models_mgr
import osutil

# modulo da importare → pacchetto da installare
LIBS = {
    "numpy": "numpy", "scipy": "scipy", "sympy": "sympy", "matplotlib": "matplotlib",
    "pandas": "pandas", "openpyxl": "openpyxl", "odf": "odfpy",
    "docx": "python-docx", "pptx": "python-pptx", "pypdf": "pypdf",
}
ENV = models_mgr.APP_HOME / "pyenv"

_PROBE = """
import importlib.util, json, os, sys
mods = %s
print(json.dumps({"missing": [m for m in mods if importlib.util.find_spec(m) is None],
                  "env": sys.prefix != sys.base_prefix or os.path.isdir(os.path.join(sys.prefix, "conda-meta")),
                  "version": list(sys.version_info[:2])}))
"""


def probe(python):
    """{"missing": [...], "env": bool, "version": [3, 12]} oppure {"error": "..."}."""
    try:
        r = subprocess.run([python, "-c", _PROBE % json.dumps(list(LIBS))], capture_output=True, text=True, timeout=60)
        if r.returncode:
            return {"error": (r.stderr or r.stdout).strip()[-400:] or f"codice {r.returncode}"}
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        return {"error": str(e)}


def env_python(env=None):
    env = env or ENV
    return env / ("Scripts/python.exe" if osutil.WINDOWS else "bin/python")


def _run(argv, log, should_stop):
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **osutil.group_kwargs())
    tail = []
    for line in p.stdout:
        line = line.rstrip()
        if line:
            tail = (tail + [line])[-15:]
            log(line)
        if should_stop():
            osutil.kill_tree(p.pid)
            raise RuntimeError("annullato")
    if p.wait():
        raise RuntimeError("\n".join(tail[-6:]) or f"codice {p.returncode}")


def install(python, log, should_stop=lambda: False):
    """Installa quello che manca. Ritorna l'interprete da usare (lo stesso, o quello del nuovo ambiente)."""
    info = probe(python)
    if "error" in info:
        raise RuntimeError(f"l'interprete {python} non parte: {info['error']}")
    if not info["missing"]:
        return python
    if not info["env"]:
        # Python di sistema: un ambiente tutto dell'app, che vede anche le librerie di sistema già installate
        if not env_python().exists():
            log("Creo l'ambiente Python dell'app…")
            _run([python, "-m", "venv", "--system-site-packages", str(ENV)], log, should_stop)
        python = str(env_python())
        info = probe(python)
        if "error" in info:
            raise RuntimeError(info["error"])
    pkgs = [LIBS[m] for m in info["missing"]]
    log("Installo " + ", ".join(pkgs) + "…")
    _run([python, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", *pkgs], log, should_stop)
    left = probe(python).get("missing", [])
    if left:
        raise RuntimeError("non installate: " + ", ".join(LIBS[m] for m in left))
    return python


if __name__ == "__main__":
    print(probe(sys.argv[1] if len(sys.argv) > 1 else sys.executable))
