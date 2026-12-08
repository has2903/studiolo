"""Generazione di immagini in locale: stable-diffusion.cpp con Z-Image Turbo.

Tutto sta in imagegen/: bin/ (sd-cli e librerie) e models/ (modello, encoder di testo, VAE).
Ogni immagine è un processo sd-cli a sé: carica i pesi (~1 s), genera e libera la GPU.
install() scarica il programma giusto per il sistema (Linux Vulkan, Windows CUDA o Vulkan, Mac con chip Apple)
e i modelli da Hugging Face.
"""
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

import models_mgr
import osutil

# accanto al programma; nell'app impacchettata (sola lettura) nella cartella dei dati del sistema
ROOT = (models_mgr.APP_HOME if getattr(sys, "frozen", False) else Path(__file__).resolve().parent) / "imagegen"
BIN = ROOT / "bin"
MODELS = ROOT / "models"
SD_CLI = BIN / ("sd-cli" + osutil.EXE)
RELEASES = "https://api.github.com/repos/leejet/stable-diffusion.cpp/releases/latest"
HF = "https://huggingface.co"
MODEL_FILES = [   # (nome, indirizzo, dimensione indicativa in GB)
    ("z_image_turbo-Q4_K.gguf", f"{HF}/leejet/Z-Image-Turbo-GGUF/resolve/main/z_image_turbo-Q4_K.gguf", 3.9),
    ("Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
     f"{HF}/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf", 2.5),
    ("ae.safetensors", f"{HF}/Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors", 0.3),
]


def pick_assets(names, system=None, machine=None, nvidia=None):
    """Quali file della release servono a questo PC (il programma, e su Windows con NVIDIA le librerie CUDA)."""
    system = system or platform.system()
    machine = (machine or platform.machine()).lower()
    if nvidia is None:
        nvidia = models_mgr.gpu() is not None

    def first(test):
        return next((n for n in names if test(n)), None)
    if system == "Linux":
        return [first(lambda n: "Linux" in n and n.endswith("-vulkan.zip"))]
    if system == "Darwin":
        return [first(lambda n: "Darwin" in n and ("arm64" in n if machine in ("arm64", "aarch64") else "x86_64" in n))]
    if system == "Windows":
        if nvidia:
            exe = first(lambda n: "-bin-win-cuda12-x64.zip" in n)
            rt = first(lambda n: n.startswith("cudart-") and "win" in n and "cu12" in n)
            if exe:
                return [exe] + ([rt] if rt else [])
        return [first(lambda n: "-bin-win-vulkan-x64.zip" in n) or first(lambda n: "-bin-win-cpu-x64.zip" in n)]
    return [None]


def _download(url, dest, log, should_stop, label):
    req = urllib.request.Request(url, headers={"User-Agent": "studiolo"})
    tmp = dest.with_name(dest.name + ".part")
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total, done = int(r.headers.get("Content-Length") or 0), 0
        while True:
            if should_stop():
                raise RuntimeError("annullato")
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
            done += len(b)
            log(f"{label}… {done / 1e6:.0f} / {total / 1e6:.0f} MB", done, total)
    tmp.replace(dest)


def install(log, should_stop=lambda: False, models=True):
    """Scarica quello che manca: il programma sd-cli e i tre modelli. log(testo, fatti, totale)."""
    MODELS.mkdir(parents=True, exist_ok=True)
    for name, url, _gb in MODEL_FILES if models else []:
        if not (MODELS / name).exists():
            _download(url, MODELS / name, log, should_stop, f"Scarico {name}")
    if SD_CLI.exists():
        return
    with urllib.request.urlopen(urllib.request.Request(RELEASES, headers={"User-Agent": "studiolo"}), timeout=20) as r:
        assets = {a["name"]: a["browser_download_url"] for a in json.load(r).get("assets", [])}
    wanted = pick_assets(list(assets))
    if not wanted or not wanted[0]:
        raise RuntimeError(f"nessuna versione di stable-diffusion.cpp per {platform.system()} {platform.machine()}")
    BIN.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        for name in wanted:
            z = Path(tmp) / name
            _download(assets[name], z, log, should_stop, "Scarico il programma per le immagini")
            with zipfile.ZipFile(z) as zf:
                zf.extractall(Path(tmp) / "x")
        # il programma può stare in una sottocartella dell'archivio: tutto quello che gli sta accanto va in bin/
        x = Path(tmp) / "x"
        cli = next(x.rglob(SD_CLI.name), None)
        if not cli:
            raise RuntimeError("archivio inatteso: manca " + SD_CLI.name)
        for folder in {cli.parent, *[d.parent for d in x.rglob("*.dll")]}:
            for f in folder.iterdir():
                if f.is_file():
                    shutil.copy2(f, BIN / f.name)
    if os.name != "nt":
        for f in BIN.iterdir():
            if f.name.startswith("sd-"):
                f.chmod(0o755)
SIZES = {"quadrata": (1024, 1024), "orizzontale": (1216, 832), "verticale": (832, 1216)}
STEP_RE = re.compile(rb"(\d+)/(\d+) - +[\d.]+(?:it/s|s/it)")


def find(pattern):
    hits = sorted(MODELS.glob(pattern))
    return hits[0] if hits else None


class ImageGen:
    def __init__(self, out_dir: Path):
        self.out_dir = out_dir
        self.procs = {}

    def files(self):
        return {"diffusion": find("z_image_turbo*.gguf"), "llm": find("Qwen3-4B*.gguf"),
                "vae": find("ae.safetensors")}

    def available(self):
        f = self.files()
        missing = [k for k, v in f.items() if not v]
        if not SD_CLI.exists():
            missing.append("sd-cli")
        return (False, "mancano: " + ", ".join(missing)) if missing else (True, "Z-Image Turbo")

    def generate(self, key, prompt, size="quadrata", seed=-1, steps=8, on_progress=None):
        """Ritorna (percorso_png, seed, secondi) oppure solleva RuntimeError."""
        ok, why = self.available()
        if not ok:
            raise RuntimeError(f"generazione immagini non installata ({why})")
        w, h = SIZES.get(size, SIZES["quadrata"])
        if seed is None or int(seed) < 0:
            seed = int.from_bytes(os.urandom(4), "little") & 0x7FFFFFFF
        self.out_dir.mkdir(parents=True, exist_ok=True)
        out = self.out_dir / f"img-{time.strftime('%Y%m%d-%H%M%S')}-{seed}.png"
        f = self.files()
        cmd = [str(SD_CLI), "--diffusion-model", str(f["diffusion"]), "--llm", str(f["llm"]),
               "--vae", str(f["vae"]), "-p", prompt, "--cfg-scale", "1.0", "--steps", str(int(steps)),
               "-W", str(w), "-H", str(h), "-s", str(seed), "--attn-type", "off,diffusion=flash",
               "-o", str(out)]
        # le librerie stanno accanto al programma
        env = dict(os.environ, LD_LIBRARY_PATH=str(BIN), PATH=str(BIN) + os.pathsep + os.environ.get("PATH", ""))
        t0 = time.monotonic()
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                             cwd=str(ROOT), **osutil.group_kwargs())
        self.procs[key] = p
        tail = b""
        try:
            buf = b""
            while True:
                chunk = p.stdout.read1(4096)
                if not chunk:
                    break
                buf = (buf + chunk)[-4096:]
                tail = (tail + chunk)[-3000:]
                m = None
                for m in STEP_RE.finditer(buf):
                    pass
                if m and on_progress:
                    on_progress(int(m.group(1)), int(m.group(2)))
                    buf = buf[m.end():]
            rc = p.wait()
        finally:
            self.procs.pop(key, None)
        if rc != 0 or not out.exists():
            if rc < 0:
                raise RuntimeError("generazione interrotta")
            err = [ln for ln in tail.decode(errors="replace").splitlines() if "[E]" in ln or "error" in ln.lower()]
            raise RuntimeError("sd-cli non ha prodotto l'immagine" + (": " + err[-1][:300] if err else ""))
        return out, seed, time.monotonic() - t0

    def stop(self, key=None):
        for k, p in list(self.procs.items()):
            if key is None or k == key:
                try:
                    osutil.kill_tree(p.pid, hard=True)
                except Exception:
                    pass
