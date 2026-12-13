"""Gestione dei modelli e del motore Ollama dentro Studiolo, senza passare da Alpaca.

- elenco dei modelli con dimensione, parametri, quantizzazione; quali sono caricati e quanta VRAM usano
- scaricare (pull, con avanzamento), eliminare, scaricare dalla memoria
- rendere l'app indipendente da Alpaca: copia del motore e dei modelli nella cartella dell'app
- aggiornare il motore all'ultima versione ufficiale di Ollama (GitHub)
Nessuna libreria esterna.
"""
import json
import os
import shutil
import subprocess
import sys
import re as _re
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

def _home(new, old):
    """La cartella nuova, oppure quella col vecchio nome dell'app (Chat Locale) se c'è già solo quella."""
    return old if old.exists() and not new.exists() else new


if sys.platform == "win32":
    APP_HOME = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "Studiolo"
elif sys.platform == "darwin":
    APP_HOME = Path.home() / "Library/Application Support/Studiolo"
else:
    APP_HOME = _home(Path.home() / ".local/share/studiolo", Path.home() / ".local/share/chat-locale")
APP_ENGINE = APP_HOME / "ollama"                 # bin/ollama + lib/ollama (CUDA)
APP_MODELS = APP_HOME / "models"


def system_ollama():
    """Ollama installato dal suo programma ufficiale (Windows, macOS) o nel PATH, se c'è."""
    for p in (shutil.which("ollama"),
              Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama.exe" if sys.platform == "win32" else None,
              Path("/Applications/Ollama.app/Contents/Resources/ollama") if sys.platform == "darwin" else None):
        if p and Path(p).exists():
            return Path(p)
    return None
ALPACA = Path.home() / ".var/app/com.jeffser.Alpaca/data"
RELEASE_API = "https://api.github.com/repos/ollama/ollama/releases/latest"
UA = "studiolo"

# modelli consigliati, scaricabili con un clic (nome Ollama, descrizione, dimensione indicativa)
SUGGESTED = [
    ("gemma4:26b", "Il modello principale: il migliore per qualità su questa scheda", "≈18 GB"),
    ("gemma4:12b", "Più veloce, un po' meno preciso", "≈8 GB"),
    ("gemma4:e4b", "Leggero, per risposte rapide", "≈7 GB"),
    ("qwen3:14b", "Alternativa forte su codice e ragionamento", "≈9 GB"),
    ("qwen3-coder:30b", "Specializzato in programmazione", "≈19 GB"),
    ("deepseek-r1:14b", "Ragionamento passo passo (matematica, logica)", "≈9 GB"),
    ("embeddinggemma", "Serve alla ricerca negli appunti per significato", "≈0.6 GB"),
    ("nomic-embed-text", "Alternativa per la ricerca per significato", "≈0.3 GB"),
]


def _get(url, timeout=10, method="GET", data=None):
    req = urllib.request.Request(url, method=method, headers={"Content-Type": "application/json", "User-Agent": UA},
                                 data=json.dumps(data).encode() if data is not None else None)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    return json.loads(raw) if raw.strip() else {}


def gpu():
    """(nome, MiB usati, MiB totali) della scheda NVIDIA, o None."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5).stdout.strip().split("\n")[0]
        name, used, total = [x.strip() for x in out.split(",")]
        return {"name": name, "used": int(used), "total": int(total)}
    except Exception:
        return None


def info(engine_url, settings, version):
    tags = _get(engine_url("/api/tags")).get("models", [])
    running = {m["name"]: m for m in _get(engine_url("/api/ps")).get("models", [])}
    models = []
    for m in sorted(tags, key=lambda x: x["name"]):
        d = m.get("details") or {}
        r = running.get(m["name"])
        models.append({"name": m["name"], "size": m.get("size", 0), "modified": m.get("modified_at", ""),
                       "params": d.get("parameter_size", ""), "quant": d.get("quantization_level", ""),
                       "family": d.get("family", ""), "embedding": "embed" in m["name"] or d.get("family") in ("bert", "nomic-bert"),
                       "loaded": bool(r), "vram": (r or {}).get("size_vram", 0), "until": (r or {}).get("expires_at", "")})
    bin_ = settings.get("ollama_bin", "")
    return {
        "models": models, "gpu": gpu(), "version": version,
        "engine_bin": bin_, "models_dir": settings.get("models_dir", ""),
        "standalone": not str(bin_).startswith(str(ALPACA)) and not str(settings.get("models_dir", "")).startswith(str(ALPACA)),
        "alpaca": ALPACA.exists(),
        "suggested": [{"name": n, "desc": d, "size": s} for n, d, s in SUGGESTED],
    }


def pull(engine_url, name, on_progress, should_stop):
    """Scarica un modello con avanzamento. on_progress(stato, completati, totale)."""
    req = urllib.request.Request(engine_url("/api/pull"), data=json.dumps({"model": name, "stream": True}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        for line in r:
            if should_stop():
                return False
            if not line.strip():
                continue
            d = json.loads(line)
            if d.get("error"):
                if name.startswith("hf.co/") and "sharded" in d["error"].lower():
                    # Hugging Face non dà a Ollama i GGUF divisi in più file: li scarichiamo noi e li importiamo
                    return pull_hf_split(engine_url, name, on_progress, should_stop)
                raise RuntimeError(d["error"])
            on_progress(d.get("status", ""), d.get("completed") or 0, d.get("total") or 0)
    return True


SPLIT_RE = _re.compile(r"-(\d{5})-of-(\d{5})\.gguf$", _re.I)
HF = "https://huggingface.co"
HF_IMPORT = APP_HOME / "hf-import"           # pezzi scaricati a metà (si riprende da qui)


def _quant_of(filename):
    stem = _re.sub(r"-\d{5}-of-\d{5}$", "", filename[:-5])
    m = None
    for m in QUANT_RE.finditer(stem):
        pass
    return m.group(1).upper() if m else ""


def hf_split_files(repo, quant):
    """I pezzi (nome, dimensione, sha256) di una quantizzazione divisa, più il proiettore per le immagini se c'è."""
    files = _get(f"{HF}/api/models/{repo}/tree/main?recursive=1", timeout=15)
    parts, proj = [], []
    for f in files:
        p = f.get("path", "")
        base = p.rsplit("/", 1)[-1]
        oid = (f.get("lfs") or {}).get("oid")
        if f.get("type") != "file" or not base.lower().endswith(".gguf") or not oid:
            continue
        item = {"path": p, "name": base, "size": f.get("size", 0), "digest": "sha256:" + oid}
        if "mmproj" in base.lower():
            proj.append(item)
        elif SPLIT_RE.search(base) and _quant_of(base) == quant.upper() and not base.lower().startswith(("mtp-", "imatrix")):
            parts.append(item)
    if not parts:
        raise RuntimeError(f"nessun file {quant} diviso in pezzi trovato in {repo}")
    parts.sort(key=lambda x: x["name"])
    want = int(SPLIT_RE.search(parts[0]["name"]).group(2))
    if len(parts) != want:
        raise RuntimeError(f"{repo}: trovati {len(parts)} pezzi di {quant} su {want}")
    if proj:
        # per le immagini basta un proiettore: F16 se c'è, altrimenti il più piccolo
        pref = [x for x in proj if "f16" in x["name"].lower() and "bf16" not in x["name"].lower()]
        parts.append(pref[0] if pref else min(proj, key=lambda x: x["size"]))
    return parts


def _blob_exists(engine_url, digest):
    try:
        req = urllib.request.Request(engine_url(f"/api/blobs/{digest}"), method="HEAD")
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status == 200
    except urllib.error.HTTPError:
        return False


def pull_hf_split(engine_url, name, on_progress, should_stop):
    """Scarica da Hugging Face un GGUF diviso in pezzi e lo importa in Ollama col nome hf.co/utente/repo:QUANT.

    I pezzi vanno in APP_HOME/hf-import (si riprende da dove si era arrivati se il download si interrompe),
    vengono caricati nel motore come blob e poi cancellati; alla fine /api/create unisce tutto in un modello."""
    repo, _, quant = name[len("hf.co/"):].partition(":")
    if not quant:
        raise RuntimeError("indica la quantizzazione, es. hf.co/utente/repo:Q4_K_M")
    parts = hf_split_files(repo, quant)
    total = sum(p["size"] for p in parts)
    done = 0
    HF_IMPORT.mkdir(parents=True, exist_ok=True)
    for p in parts:
        if _blob_exists(engine_url, p["digest"]):
            done += p["size"]
            on_progress(f"pulling {p['digest'][7:19]}", done, total)
            continue
        tmp = HF_IMPORT / (p["digest"][7:] + ".part")
        have = tmp.stat().st_size if tmp.exists() else 0
        if have < p["size"]:
            req = urllib.request.Request(f"{HF}/{repo}/resolve/main/{p['path']}",
                                         headers={"User-Agent": UA, **({"Range": f"bytes={have}-"} if have else {})})
            with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "ab" if have and r.status == 206 else "wb") as out:
                if r.status != 206:
                    have = 0
                while True:
                    if should_stop():
                        return False
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    out.write(chunk)
                    have += len(chunk)
                    on_progress(f"pulling {p['digest'][7:19]}", done + have, total)
        if tmp.stat().st_size != p["size"]:
            raise RuntimeError(f"download incompleto: {p['name']}")
        on_progress(f"importing {p['name']}", done + p["size"], total)
        with open(tmp, "rb") as f:
            # il motore ricalcola lo sha256: se il file è rovinato rifiuta il blob
            req = urllib.request.Request(engine_url(f"/api/blobs/{p['digest']}"), data=f, method="POST",
                                         headers={"Content-Length": str(p["size"]),
                                                  "Content-Type": "application/octet-stream"})
            try:
                urllib.request.urlopen(req, timeout=3600).close()
            except urllib.error.HTTPError as e:
                tmp.unlink(missing_ok=True)
                raise RuntimeError(f"il motore ha rifiutato {p['name']}: {e.read().decode(errors='replace')[:200]}")
        tmp.unlink(missing_ok=True)
        done += p["size"]
    on_progress("writing manifest", total, total)
    req = urllib.request.Request(engine_url("/api/create"), headers={"Content-Type": "application/json"},
                                 data=json.dumps({"model": name, "stream": True,
                                                  "files": {p["name"]: p["digest"] for p in parts}}).encode())
    with urllib.request.urlopen(req, timeout=3600) as r:
        for line in r:
            if line.strip():
                d = json.loads(line)
                if d.get("error"):
                    raise RuntimeError(d["error"])
                on_progress(d.get("status", ""), total, total)
    return True


def delete(engine_url, name):
    _get(engine_url("/api/delete"), method="DELETE", data={"model": name})


def unload(engine_url, name):
    _get(engine_url("/api/generate"), timeout=30, method="POST", data={"model": name, "keep_alive": 0})


def make_standalone(settings, log):
    """Copia il motore di Alpaca e sposta i modelli nella cartella dell'app (~/.local/share/studiolo).

    Il motore viene copiato (su btrfs la copia è istantanea e non occupa spazio in più). I modelli vengono
    SPOSTATI (stesso disco: istantaneo) e al loro posto resta un collegamento, così Alpaca, se c'è ancora,
    continua a vederli. Ritorna le nuove impostazioni."""
    APP_HOME.mkdir(parents=True, exist_ok=True)
    new = {}
    src_bin = Path(settings.get("ollama_bin", ""))
    if not (APP_ENGINE / "bin/ollama").exists():
        src_root = src_bin.parent.parent if src_bin.exists() else None
        if not src_root or not (src_root / "lib").exists():
            raise RuntimeError("motore di partenza non trovato: usa \"Aggiorna motore\" per scaricarlo")
        log("Copio il motore nella cartella dell'app…")
        tmp = APP_HOME / "ollama.tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        subprocess.run(["cp", "-a", "--reflink=auto", str(src_root), str(tmp)], check=True)
        tmp.rename(APP_ENGINE)
    new["ollama_bin"] = str(APP_ENGINE / "bin/ollama")

    src_models = Path(settings.get("models_dir", ""))
    if src_models.resolve() != APP_MODELS.resolve():
        if APP_MODELS.exists() and any(APP_MODELS.iterdir()):
            log("La cartella dei modelli dell'app esiste già: la uso così com'è.")
        elif src_models.is_dir() and not src_models.is_symlink():
            log("Sposto i modelli nella cartella dell'app…")
            if APP_MODELS.exists():
                APP_MODELS.rmdir()
            shutil.move(str(src_models), str(APP_MODELS))   # stesso disco: rinomina, istantaneo
            src_models.symlink_to(APP_MODELS, target_is_directory=True)
        else:
            APP_MODELS.mkdir(parents=True, exist_ok=True)
    new["models_dir"] = str(APP_MODELS)
    return new


def latest_version():
    if not sys.platform.startswith("linux"):
        raise RuntimeError("su Windows e macOS Ollama si aggiorna dal suo programma (ollama.com/download)")
    d = _get(RELEASE_API, timeout=15)
    tag = d.get("tag_name", "").lstrip("v")
    asset = next((a for a in d.get("assets", []) if a["name"] == "ollama-linux-amd64.tar.zst"), None)
    return tag, (asset or {}).get("browser_download_url"), (asset or {}).get("size", 0)


def update_engine(url, size, log, should_stop):
    """Scarica l'ultima versione ufficiale e la mette al posto del motore dell'app (il vecchio resta in ollama.old)."""
    APP_HOME.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=APP_HOME) as tmpd:
        arch = Path(tmpd) / "ollama.tar.zst"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r, open(arch, "wb") as f:
            done = 0
            while True:
                if should_stop():
                    raise RuntimeError("annullato")
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                log(f"Scarico il motore… {done / 1e6:.0f} / {size / 1e6:.0f} MB", done, size)
        log("Estraggo…")
        out = Path(tmpd) / "x"
        out.mkdir()
        subprocess.run(["tar", "--zstd", "-xf", str(arch), "-C", str(out)], check=True)
        if not (out / "bin/ollama").exists():
            raise RuntimeError("archivio inatteso: manca bin/ollama")
        old = APP_HOME / "ollama.old"
        shutil.rmtree(old, ignore_errors=True)
        if APP_ENGINE.exists():
            APP_ENGINE.rename(old)
        out.rename(APP_ENGINE)
    return str(APP_ENGINE / "bin/ollama")


# ---------- ricerca di modelli aperti: libreria di Ollama + GGUF su Hugging Face ----------
import html as _html
import re as _re
import urllib.parse as _up


def _page(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _gb(text):
    m = _re.match(r"([\d.]+)\s*(GB|MB|KB|TB)", text or "")
    if not m:
        return None
    return float(m.group(1)) * {"KB": 1e-6, "MB": 1e-3, "GB": 1, "TB": 1e3}[m.group(2)]


def _txt(s):
    return _html.unescape(_re.sub(r"<[^>]+>", "", s)).strip()


def search_ollama(q, page=1):
    """Modelli della libreria di ollama.com (la ricerca del sito). Ritorna (risultati, ce_ne_sono_altri)."""
    s = _page(f"https://ollama.com/search?{_up.urlencode({'q': q, 'page': page})}")
    out = []
    for li in _re.findall(r'<li\b[^>]*>(.*?)</li>', s, _re.S):
        m = _re.search(r'href="/library/([^"]+)"', li)
        if not m:
            continue
        spans = _re.findall(r'<span\s+class="inline-flex items-center rounded-md ([^"]*)"[^>]*>([^<]+)</span>', li)
        caps = [t.strip() for c, t in spans if "indigo" in c]
        sizes = [t.strip() for c, t in spans if "blue" in c]
        desc = _re.search(r'<p class="[^"]*line-clamp[^"]*">(.*?)</p>', li, _re.S)
        dl = _re.search(r'title="([\d,]+) downloads"', li)
        upd = _re.search(r'title="Updated ([^"]+)"', li)
        out.append({"source": "ollama", "name": m.group(1), "desc": _txt(desc.group(1)) if desc else "",
                    "caps": caps, "sizes": sizes, "downloads": int(dl.group(1).replace(",", "")) if dl else 0,
                    "updated": upd.group(1) if upd else ""})
    more = 'data-has-more="true"' in s
    return out, more


def ollama_variants(name):
    """Le versioni (tag) di un modello di ollama.com con peso del download e memoria che serve."""
    s = _page(f"https://ollama.com/library/{_up.quote(name)}/tags")
    out, seen = [], set()
    for block in _re.findall(r'<a href="/library/[^"]+" class="md:hidden[^"]*"[^>]*>(.*?)</a>', s, _re.S):
        tag = _re.search(r'group-hover:underline">([^<]+)<', block)
        t = _txt(block)
        if not tag:
            continue
        tag = tag.group(1).strip()
        sz = _re.search(r"•\s*([\d.]+\s*[KMGT]B)(?:\s*-\s*([\d.]+\s*[KMGT]B))?", t)
        if not sz or tag in seen or tag.endswith("cloud"):
            continue
        seen.add(tag)
        ctx = _re.search(r"([\d.]+[KM]?) context window", t)
        inp = _re.search(r"([A-Za-z, ]+) input", t)
        size = _gb(sz.group(1))
        out.append({"name": tag, "size": size, "usage": _gb(sz.group(2)) if sz.group(2) else size,
                    "ctx": ctx.group(1) if ctx else "", "input": inp.group(1).strip() if inp else ""})
    return out


def search_hf(q, limit=24):
    """Modelli GGUF su Hugging Face (Ollama li scarica come hf.co/utente/modello)."""
    url = "https://huggingface.co/api/models?" + _up.urlencode(
        {"search": q, "filter": "gguf", "sort": "downloads", "direction": -1, "limit": limit})
    out = []
    for m in _get(url, timeout=12):
        if m.get("gated") or m.get("private"):
            continue
        tags = m.get("tags", [])
        caps = []
        if m.get("pipeline_tag") == "image-text-to-text" or "image-text-to-text" in tags:
            caps.append("vision")
        if any("embedding" in t or t == "sentence-similarity" for t in tags + [m.get("pipeline_tag") or ""]):
            caps.append("embedding")
        base = next((t.split(":", 2)[-1] for t in tags if t.startswith("base_model:") and t.count(":") == 2
                     and t.split(":")[1] == "quantized"), "")
        out.append({"source": "hf", "name": m["id"], "desc": ("da " + base) if base else (m.get("pipeline_tag") or ""),
                    "caps": caps, "sizes": [], "downloads": m.get("downloads", 0),
                    "updated": (m.get("lastModified") or "")[:10], "likes": m.get("likes", 0)})
    return out


QUANT_RE = _re.compile(r"((?:UD-)?(?:I?Q\d(?:_[A-Z0-9]+)*|BF16|F16|F32))", _re.I)


def hf_variants(repo):
    """Le quantizzazioni GGUF di un repository HF, con dimensione (somma dei pezzi se è diviso)."""
    files = _get(f"https://huggingface.co/api/models/{repo}/tree/main?recursive=1", timeout=15)
    quants, mmproj = {}, 0
    for f in files:
        p = f.get("path", "")
        if f.get("type") != "file" or not p.lower().endswith(".gguf"):
            continue
        low = p.lower().rsplit("/", 1)[-1]
        if "mmproj" in low:
            mmproj = max(mmproj, f.get("size", 0)) if not mmproj else min(mmproj, f.get("size", 0))
            continue
        if low.startswith(("mtp-", "imatrix")):
            continue
        stem = _re.sub(r"-\d{5}-of-\d{5}$", "", p.rsplit("/", 1)[-1][:-5])
        m = None
        for m in QUANT_RE.finditer(stem):
            pass
        if not m:
            continue
        q = m.group(1).upper().replace("UD-", "UD-")
        quants[q] = quants.get(q, 0) + f.get("size", 0)
    out = []
    for q, size in quants.items():
        gb = size / 1e9
        out.append({"name": f"hf.co/{repo}:{q}", "quant": q, "size": gb,
                    "usage": gb + mmproj / 1e9 + max(0.5, gb * 0.12), "ctx": "", "input": "Text, Image" if mmproj else "Text"})
    out.sort(key=lambda x: x["size"])
    return out


def ram_gb():
    try:
        if sys.platform == "win32":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("avail", ctypes.c_ulonglong), ("pf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong),
                            ("vt", ctypes.c_ulonglong), ("va", ctypes.c_ulonglong), ("ve", ctypes.c_ulonglong)]
            m = MS()
            m.len = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.total / 1e9
        if sys.platform == "darwin":
            return int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout) / 1e9
        for line in open("/proc/meminfo"):
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) / 1e6
    except (OSError, ValueError):
        pass
    return 0


def fit(usage_gb, vram_gb, ram=None):
    """'gpu' sta tutto sulla scheda video, 'split' in parte sul processore (più lento), 'no' troppo grande."""
    if usage_gb is None or not vram_gb:
        return ""
    if usage_gb <= vram_gb * 0.92:
        return "gpu"
    ram = ram if ram is not None else ram_gb()
    return "split" if usage_gb <= vram_gb * 0.92 + ram * 0.6 else "no"
