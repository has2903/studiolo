"""Microfono e registrazione su ogni sistema: PipeWire (pw-record) su Linux, sounddevice altrove.
Campioni sempre a 16 bit, mono, little-endian."""
import queue
import shutil
import signal
import subprocess
import sys
import threading
import wave
from functools import lru_cache


@lru_cache(maxsize=None)
def pw_raw(tool):
    """PipeWire 1.6 su stdin/stdout usa un formato con intestazione (AU, big-endian) invece dei campioni nudi:
    --raw li rimette nudi. Le versioni vecchie non hanno l'opzione e sono già nude."""
    try:
        h = subprocess.run([tool, "--help"], capture_output=True, text=True, timeout=5)
        return ("--raw",) if "--raw" in (h.stdout + h.stderr) else ()
    except Exception:
        return ()


def use_pipewire():
    return sys.platform.startswith("linux") and shutil.which("pw-record") is not None


def available():
    if use_pipewire():
        return True, ""
    try:
        import sounddevice  # noqa: F401
        return True, ""
    except Exception as e:     # anche OSError: manca la libreria PortAudio
        return False, f"microfono non disponibile: {e}"


class Mic:
    """Flusso continuo dal microfono: read(n) dà n byte (meno solo se il microfono si chiude)."""

    def __init__(self, rate=16000):
        self.rate = rate
        self.proc = self.stream = None
        if use_pipewire():
            self.proc = subprocess.Popen(["pw-record", *pw_raw("pw-record"), "--rate", str(rate), "--channels", "1",
                                          "--format", "s16", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            return
        import sounddevice as sd
        self.q, self.buf, self.closed = queue.Queue(), b"", False
        self.stream = sd.RawInputStream(samplerate=rate, channels=1, dtype="int16", blocksize=480,
                                        callback=lambda data, frames, t, status: self.q.put(bytes(data)))
        self.stream.start()

    def read(self, n):
        if self.proc:
            return self.proc.stdout.read(n)
        while len(self.buf) < n and not self.closed:
            try:
                self.buf += self.q.get(timeout=0.5)
            except queue.Empty:
                continue
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def close(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        if self.stream:
            self.closed = True
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass


class Recorder:
    """Registra in un file wav finché non si chiama stop()."""

    def __init__(self, path, rate=16000):
        self.path, self.rate = path, rate
        self.proc = self.mic = self.thread = None

    def start(self):
        if use_pipewire():
            self.proc = subprocess.Popen(["pw-record", "--rate", str(self.rate), "--channels", "1", "--format", "s16",
                                          str(self.path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        self.mic = Mic(self.rate)
        self.thread = threading.Thread(target=self._write, daemon=True)
        self.thread.start()

    def _write(self):
        with wave.open(str(self.path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.rate)
            while True:
                b = self.mic.read(3200)
                if not b:
                    break
                w.writeframes(b)

    def stop(self):
        if self.proc:
            self.proc.send_signal(signal.SIGINT)   # SIGINT: pw-record chiude bene il file wav
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None
        if self.mic:
            self.mic.close()
            self.thread.join(timeout=3)
            self.mic = None
