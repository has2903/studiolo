"""Processo della voce, nell'ambiente micromamba "studiolo-voice" (faster-whisper + piper-tts).

Parla con studiolo.py/voice.py su stdin/stdout, una riga JSON per messaggio:
  {"op": "stt", "id": n, "wav": percorso, "lang": "auto"|"it"|"en"}   -> {"id": n, "text": ..., "lang": ...}
  {"op": "say", "id": n, "text": ..., "voice": percorso .onnx, "speed": 1.0} -> mette in coda la frase da dire
  {"op": "stop"}                                                      -> ferma subito la voce e svuota la coda
Quando la coda della voce si svuota scrive {"event": "said", "id": ultimo id}.
Avvio: {"event": "ready", "stt": modello}.
"""
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import wave


def pw_raw(tool):
    """PipeWire 1.6 su stdin/stdout usa un formato con intestazione (AU, big-endian) invece dei campioni nudi:
    --raw li rimette nudi. Le versioni vecchie non hanno l'opzione e sono già nude."""
    try:
        h = subprocess.run([tool, "--help"], capture_output=True, text=True, timeout=5)
        return ["--raw"] if "--raw" in (h.stdout + h.stderr) else []
    except Exception:
        return []

out_lock = threading.Lock()


PW_RAW = pw_raw("pw-cat")
USE_PW = sys.platform.startswith("linux") and shutil.which("pw-cat") is not None


class SdPlayer:
    """Come il processo pw-cat (poll, stdin.write, stdin.close, wait, kill) ma con sounddevice: Windows, macOS."""

    def __init__(self, rate):
        import sounddevice as sd
        self.stream = sd.RawOutputStream(samplerate=rate, channels=1, dtype="int16")
        self.stream.start()
        self.stdin, self.done = self, False

    def poll(self):
        return 0 if self.done else None

    def write(self, b):
        self.stream.write(b)

    def flush(self):
        pass

    def close(self):              # stop() aspetta che sia suonato tutto
        if not self.done:
            self.done = True
            self.stream.stop()
            self.stream.close()

    def wait(self, timeout=None):
        return 0

    def kill(self):
        if not self.done:
            self.done = True
            self.stream.abort()
            self.stream.close()


def open_player(rate):
    if not USE_PW:
        return SdPlayer(rate)
    return subprocess.Popen(["pw-cat", "--playback", *PW_RAW, "--rate", str(rate), "--channels", "1",
                             "--format", "s16", "-"], stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def emit(obj):
    with out_lock:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
        sys.stdout.flush()


STT_MODEL = sys.argv[1] if len(sys.argv) > 1 else "large-v3-turbo"
_stt = None


def stt():
    global _stt
    if _stt is None:
        from faster_whisper import WhisperModel
        # su CPU (la scheda video è occupata dal modello di chat), int8: veloce e leggero.
        # Prima dalla cache senza rete; solo la prima volta il modello si scarica (~1,6 GB per large-v3-turbo)
        kw = dict(device="cpu", compute_type="int8", cpu_threads=min(8, max(2, (os.cpu_count() or 4) - 2)))
        try:
            _stt = WhisperModel(STT_MODEL, local_files_only=True, **kw)
        except Exception:
            _stt = WhisperModel(STT_MODEL, **kw)
    return _stt


_voices = {}


def piper_mod():
    try:
        import piper_tts as m  # nome nuovo del pacchetto
    except ImportError:
        import piper as m
    return m


def voice(path):
    if path not in _voices:
        PiperVoice = piper_mod().PiperVoice
        _voices[path] = PiperVoice.load(path)
    return _voices[path]


say_q = queue.Queue()
player = {"proc": None, "gen": 0}


def speaker():
    """Dice le frasi in coda una dopo l'altra, in un unico flusso audio (niente pause tra le frasi)."""
    while True:
        item = say_q.get()
        gen = player["gen"]
        if item.get("gen") != gen:
            continue
        try:
            v = voice(item["voice"])
            cfg = piper_mod().SynthesisConfig(length_scale=1.0 / max(0.5, min(2.0, float(item.get("speed") or 1.0))))
            rate = v.config.sample_rate
            if not player["proc"] or player["proc"].poll() is not None:
                player["proc"] = open_player(rate)
            for chunk in v.synthesize(item["text"], syn_config=cfg):
                if player["gen"] != gen:
                    break
                player["proc"].stdin.write(chunk.audio_int16_bytes)
                player["proc"].stdin.flush()
        except Exception as e:
            emit({"event": "error", "error": f"voce: {type(e).__name__}: {e}"})
        if say_q.empty() and player["gen"] == gen:
            # chiude il flusso così pw-cat finisce di suonare quello che ha, poi avvisa
            p = player["proc"]
            player["proc"] = None
            if p:
                try:
                    p.stdin.close()
                    p.wait(timeout=60)
                except Exception:
                    pass
            if player["gen"] == gen:
                emit({"event": "said", "id": item.get("id")})


def stop_voice():
    player["gen"] += 1
    while not say_q.empty():
        try:
            say_q.get_nowait()
        except queue.Empty:
            break
    p = player["proc"]
    player["proc"] = None
    if p and p.poll() is None:
        p.kill()


def transcribe(req):
    path = req["wav"]
    try:
        with wave.open(path) as w:
            if w.getnframes() < w.getframerate() * 0.25:
                return {"id": req.get("id"), "text": ""}
        lang = req.get("lang") or "auto"
        model = stt()
        # audio letto qui (wav 16 kHz mono) invece che con PyAV: più semplice e senza problemi di versione
        import numpy as np
        with wave.open(path) as w:
            pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        path = pcm.astype(np.float32) / 32768.0
        kw = {"beam_size": 1, "vad_filter": False, "condition_on_previous_text": False, "without_timestamps": True}
        if lang == "auto":
            segs, info = model.transcribe(path, **kw)
            lang = info.language
            if lang not in ("it", "en"):
                segs, info = model.transcribe(path, language="it", **kw)
                lang = "it"
        else:
            segs, info = model.transcribe(path, language=lang, **kw)
        text = " ".join(s.text.strip() for s in segs).strip()
        return {"id": req.get("id"), "text": text, "lang": lang}
    except Exception as e:
        return {"id": req.get("id"), "error": f"{type(e).__name__}: {e}"}


def main():
    threading.Thread(target=speaker, daemon=True).start()
    emit({"event": "ready", "stt": STT_MODEL})
    stt_q = queue.Queue()

    def stt_loop():
        while True:
            emit(transcribe(stt_q.get()))
    threading.Thread(target=stt_loop, daemon=True).start()
    for line in sys.stdin:
        try:
            req = json.loads(line)
        except ValueError:
            continue
        op = req.get("op")
        if op == "stt":
            stt_q.put(req)
        elif op == "say":
            req["gen"] = player["gen"]
            say_q.put(req)
        elif op == "stop":
            stop_voice()
        elif op == "warm":
            threading.Thread(target=lambda: (stt(), req.get("voice") and voice(req["voice"])), daemon=True).start()
    stop_voice()


if __name__ == "__main__":
    main()
