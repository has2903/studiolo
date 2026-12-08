"""Voce naturale (Piper), trascrizione senza Alpaca (faster-whisper) e conversazione a mani libere.

Il lavoro pesante lo fa voice_worker.py, nell'ambiente micromamba "studiolo-voice". Qui ci sono:
- VoiceEngine: avvia il processo, trascrive file wav, mette in coda frasi da dire, ferma la voce
- Conversation: ascolta il microfono di continuo (pw-record), capisce da solo quando inizi e finisci di
  parlare (energia del segnale con soglia adattiva), e se parli mentre gemma sta parlando la interrompe.
"""
import array
import functools
import json
import math
import os
import subprocess
import threading
import time
import urllib.request
import wave
from pathlib import Path

import models_mgr

ENV_PY = next((p for p in (Path.home() / f"micromamba/envs/{n}/bin/python" for n in ("studiolo-voice", "chatlocale-voice"))
               if p.exists()), Path.home() / "micromamba/envs/studiolo-voice/bin/python")   # chatlocale-voice: nome vecchio
WORKER = Path(__file__).with_name("voice_worker.py")
VOICES_DIR = models_mgr.APP_HOME / "piper"
AUDIO_DIR = Path.home() / ".cache/studiolo"
HF = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0"
# voci Piper scaricabili: nome -> (cartella sul sito, descrizione)
PIPER_VOICES = {
    "it_IT-paola-medium": ("it/it_IT/paola/medium", "Paola (italiano, donna)"),
    "it_IT-riccardo-x_low": ("it/it_IT/riccardo/x_low", "Riccardo (italiano, uomo, qualità bassa)"),
    "en_US-lessac-medium": ("en/en_US/lessac/medium", "Lessac (inglese, donna)"),
    "en_GB-alan-medium": ("en/en_GB/alan/medium", "Alan (inglese, uomo)"),
}


@functools.lru_cache(maxsize=None)
def pw_raw(tool):
    """PipeWire 1.6 su stdin/stdout usa un formato con intestazione (AU, big-endian) invece dei campioni nudi:
    --raw li rimette nudi. Le versioni vecchie non hanno l'opzione e sono già nude."""
    try:
        h = subprocess.run([tool, "--help"], capture_output=True, text=True, timeout=5)
        return ["--raw"] if "--raw" in (h.stdout + h.stderr) else []
    except Exception:
        return []


def available():
    return ENV_PY.exists()


def voice_path(name):
    return VOICES_DIR / f"{name}.onnx"


def installed_voices():
    return [n for n in PIPER_VOICES if voice_path(n).exists() and voice_path(n).with_suffix(".onnx.json").exists()]


def download_voice(name, progress=None):
    folder, _ = PIPER_VOICES[name]
    VOICES_DIR.mkdir(parents=True, exist_ok=True)
    for suffix in (".onnx.json", ".onnx"):
        dest = VOICES_DIR / f"{name}{suffix}"
        if dest.exists():
            continue
        tmp = dest.with_suffix(dest.suffix + ".part")
        with urllib.request.urlopen(f"{HF}/{folder}/{name}{suffix}", timeout=60) as r, open(tmp, "wb") as f:
            total, done = int(r.headers.get("Content-Length") or 0), 0
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
                done += len(b)
                if progress and total:
                    progress(done, total)
        tmp.rename(dest)


class VoiceEngine:
    def __init__(self, stt_model="large-v3-turbo"):
        self.stt_model = stt_model
        self.proc = None
        self.lock = threading.Lock()
        self.pending = {}     # id -> [Event, risposta]
        self.next_id = 0
        self.on_said = None   # callback(id) quando la voce ha finito la coda
        self.on_error = None

    def ensure(self):
        with self.lock:
            if self.proc and self.proc.poll() is None:
                return
            if not available():
                raise RuntimeError("ambiente della voce non installato (vedi README: studiolo-voice)")
            self.proc = subprocess.Popen([str(ENV_PY), str(WORKER), self.stt_model], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
            line = self.proc.stdout.readline()
            if not line or not json.loads(line).get("event") == "ready":
                raise RuntimeError("processo della voce non partito")
            threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()

    def _reader(self, proc):
        for line in proc.stdout:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("event") == "said":
                if self.on_said:
                    self.on_said(d.get("id"))
            elif d.get("event") == "error":
                if self.on_error:
                    self.on_error(d.get("error"))
            elif "id" in d and d["id"] in self.pending:
                ev = self.pending[d["id"]]
                ev[1] = d
                ev[0].set()

    def _send(self, obj):
        self.ensure()
        self.proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def _id(self):
        self.next_id += 1
        return self.next_id

    def warm(self, voice=None):
        try:
            self._send({"op": "warm", "voice": str(voice) if voice else None})
        except Exception:
            pass

    def transcribe(self, wav, lang="auto", timeout=120):
        i = self._id()
        ev = [threading.Event(), None]
        self.pending[i] = ev
        try:
            self._send({"op": "stt", "id": i, "wav": str(wav), "lang": lang})
            if not ev[0].wait(timeout):
                return {"error": "trascrizione troppo lenta"}
            return ev[1]
        finally:
            self.pending.pop(i, None)

    def say(self, text, voice, speed=1.0):
        i = self._id()
        self._send({"op": "say", "id": i, "text": text, "voice": str(voice), "speed": speed})
        return i

    def stop(self):
        try:
            if self.proc and self.proc.poll() is None:
                self._send({"op": "stop"})
        except Exception:
            pass

    def shutdown(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.close()
                self.proc.terminate()
                self.proc.wait(timeout=3)
            except Exception:
                self.proc.kill()


class Conversation:
    """Ascolto continuo con rilevamento della voce. Callback:
       on_state(stato)        'ascolto' | 'parli' | 'trascrivo' | ...
       on_utterance(wav)      una frase finita (file wav 16 kHz)
       on_barge()             hai parlato mentre gemma parlava: va interrotta
    """
    RATE = 16000
    FRAME = 480            # 30 ms
    START_MS = 210         # voce continua per iniziare una frase
    END_MS = 850           # silenzio per chiuderla
    BARGE_MS = 330         # voce continua per interrompere gemma
    MAX_S = 45

    def __init__(self, on_state, on_utterance, on_barge):
        self.on_state, self.on_utterance, self.on_barge = on_state, on_utterance, on_barge
        self.proc = None
        self.running = False
        self.speaking = False   # gemma sta parlando (soglia più alta: le casse non devono interromperla)
        self.paused = False     # mentre gemma pensa non si registra nulla di nuovo
        self.noise = 120.0

    def start(self):
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen(["pw-record", *pw_raw("pw-record"), "--rate", str(self.RATE), "--channels", "1", "--format", "s16", "-"],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.running = True
        threading.Thread(target=self._loop, daemon=True).start()

    def stop(self):
        self.running = False
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        self.proc = None

    def _loop(self):
        frame_ms = 1000 * self.FRAME / self.RATE
        voiced, silent, in_speech, buf, pre = 0, 0, False, [], []
        self.on_state("ascolto")
        while self.running and self.proc:
            raw = self.proc.stdout.read(self.FRAME * 2)
            if not raw or len(raw) < self.FRAME * 2:
                break
            a = array.array("h", raw)
            rms = math.sqrt(sum(x * x for x in a) / len(a))
            thr = max(260.0, self.noise * 3.2) * (2.6 if self.speaking else 1.0)
            loud = rms > thr
            if not in_speech and not loud:
                # il rumore di fondo si aggiorna lentamente, solo nei momenti di silenzio
                self.noise = 0.97 * self.noise + 0.03 * rms
            if self.paused and not self.speaking:
                voiced = 0
                continue
            if self.speaking:
                voiced = voiced + 1 if loud else 0
                if voiced * frame_ms >= self.BARGE_MS:
                    # interruzione: questa voce diventa l'inizio della prossima domanda
                    self.speaking = False
                    self.paused = False
                    self.on_barge()
                    in_speech, buf, silent = True, pre[-12:] + [raw], 0
                    self.on_state("parli")
                pre = (pre + [raw])[-12:]
                continue
            if not in_speech:
                pre = (pre + [raw])[-12:]
                voiced = voiced + 1 if loud else max(0, voiced - 1)
                if voiced * frame_ms >= self.START_MS:
                    in_speech, buf, silent = True, list(pre), 0
                    self.on_state("parli")
                continue
            buf.append(raw)
            silent = 0 if loud else silent + 1
            if silent * frame_ms >= self.END_MS or len(buf) * frame_ms >= self.MAX_S * 1000:
                in_speech, voiced, pre = False, 0, []
                wav = AUDIO_DIR / f"conv-{int(time.time() * 1000)}.wav"
                with wave.open(str(wav), "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(self.RATE)
                    w.writeframes(b"".join(buf))
                buf = []
                self.on_utterance(wav)
        self.running = False
