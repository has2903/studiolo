"""Generazione di immagini in locale: stable-diffusion.cpp (Vulkan) con Z-Image Turbo.

Tutto sta in imagegen/: bin/ (sd-cli e librerie) e models/ (modello, encoder di testo, VAE).
Ogni immagine è un processo sd-cli a sé: carica i pesi (~1 s), genera e libera la GPU.
"""
import os
import re
import signal
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "imagegen"
BIN = ROOT / "bin"
MODELS = ROOT / "models"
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
        if not (BIN / "sd-cli").exists():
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
        cmd = [str(BIN / "sd-cli"), "--diffusion-model", str(f["diffusion"]), "--llm", str(f["llm"]),
               "--vae", str(f["vae"]), "-p", prompt, "--cfg-scale", "1.0", "--steps", str(int(steps)),
               "-W", str(w), "-H", str(h), "-s", str(seed), "--attn-type", "off,diffusion=flash",
               "-o", str(out)]
        env = dict(os.environ, LD_LIBRARY_PATH=str(BIN))
        t0 = time.monotonic()
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                             cwd=str(ROOT), start_new_session=True)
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
            if rc < 0 or rc == -signal.SIGKILL:
                raise RuntimeError("generazione interrotta")
            err = [ln for ln in tail.decode(errors="replace").splitlines() if "[E]" in ln or "error" in ln.lower()]
            raise RuntimeError("sd-cli non ha prodotto l'immagine" + (": " + err[-1][:300] if err else ""))
        return out, seed, time.monotonic() - t0

    def stop(self, key=None):
        for k, p in list(self.procs.items()):
            if key is None or k == key:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except Exception:
                    pass
