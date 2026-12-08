"""Dettatura: registra dal microfono (PipeWire) e trascrive con Whisper.

Il motore Whisper è quello già presente in Alpaca (python + torch + modello in
~/.var/app/com.jeffser.Alpaca/data/whisper): lo usiamo con `flatpak run --command=python3`,
in un processo che resta aperto così il modello si carica una volta sola.
Lingue: italiano o inglese, riconosciute da sole.
"""
import json
import os
import signal
import subprocess
import threading
import time
from pathlib import Path

ALPACA = Path.home() / ".var/app/com.jeffser.Alpaca"
WHISPER_DIR = ALPACA / "data/whisper"
# cartella visibile sia fuori sia dentro il sandbox di Alpaca
AUDIO_DIR = ALPACA / "cache/chat-locale"

WORKER = r'''
import sys, json, os, warnings
warnings.filterwarnings("ignore")
import whisper, torch
torch.set_num_threads(max(1, (os.cpu_count() or 4) - 2))
model = whisper.load_model(sys.argv[1])
print(json.dumps({"ready": True}), flush=True)
for line in sys.stdin:
    try:
        req = json.loads(line)
        audio = whisper.load_audio(req["wav"])
        lang = req.get("lang") or "auto"
        if lang == "auto":
            mel = whisper.log_mel_spectrogram(whisper.pad_or_trim(audio), model.dims.n_mels).to(model.device)
            _, probs = model.detect_language(mel)
            lang = max(("it", "en"), key=lambda l: probs.get(l, 0))
        r = model.transcribe(audio, language=lang, fp16=False, temperature=0.0,
                             condition_on_previous_text=False)
        print(json.dumps({"text": r["text"].strip(), "lang": lang}), flush=True)
    except Exception as e:
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}), flush=True)
'''


def best_model():
    """Il modello Whisper più grande disponibile nella cartella di Alpaca."""
    order = ["large-v3-turbo", "turbo", "large-v3", "medium", "small", "base", "tiny"]
    have = {p.stem: p for p in WHISPER_DIR.glob("*.pt")}
    for name in order:
        if name in have:
            return have[name]
    return next(iter(have.values()), None)


class Dictation:
    def __init__(self):
        self.rec = None
        self.wav = None
        self.worker = None
        self.lock = threading.Lock()

    def available(self):
        if not best_model():
            return False, "nessun modello Whisper trovato in Alpaca"
        if not shutil_which("pw-record"):
            return False, "pw-record non trovato"
        return True, best_model().stem

    # ----- registrazione -----
    def start(self, warm=True):
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        self.wav = AUDIO_DIR / f"dettatura-{int(time.time() * 1000)}.wav"
        self.rec = subprocess.Popen(["pw-record", "--rate", "16000", "--channels", "1", "--format", "s16",
                                     str(self.wav)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # il modello intanto si carica, così la trascrizione parte subito
        if warm:
            threading.Thread(target=self._ensure_worker, daemon=True).start()

    def stop(self):
        """Ferma la registrazione e ritorna il file audio (o None)."""
        if not self.rec:
            return None
        self.rec.send_signal(signal.SIGINT)  # SIGINT: pw-record chiude bene il file wav
        try:
            self.rec.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.rec.kill()
        self.rec = None
        return self.wav

    def cancel(self):
        wav = self.stop()
        if wav:
            wav.unlink(missing_ok=True)

    # ----- trascrizione -----
    def _ensure_worker(self):
        with self.lock:
            if self.worker and self.worker.poll() is None:
                return
            model = best_model()
            self.worker = subprocess.Popen(
                ["flatpak", "run", "--command=python3", "com.jeffser.Alpaca", "-c", WORKER, str(model)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
            line = self.worker.stdout.readline()
            if not line or not json.loads(line).get("ready"):
                raise RuntimeError("motore Whisper non partito")

    def transcribe(self, wav, lang="auto"):
        try:
            if wav.stat().st_size < 8000:  # meno di ~0,2 s
                return {"text": ""}
            self._ensure_worker()
            with self.lock:
                self.worker.stdin.write(json.dumps({"wav": str(wav), "lang": lang}) + "\n")
                self.worker.stdin.flush()
                line = self.worker.stdout.readline()
            return json.loads(line) if line else {"error": "il motore Whisper si è chiuso"}
        except Exception as e:
            return {"error": f"{type(e).__name__}: {e}"}
        finally:
            wav.unlink(missing_ok=True)

    def shutdown(self):
        self.cancel()
        if self.worker and self.worker.poll() is None:
            try:
                self.worker.stdin.close()
                self.worker.terminate()
                self.worker.wait(timeout=3)
            except Exception:
                self.worker.kill()


def shutil_which(cmd):
    import shutil
    return shutil.which(cmd)
