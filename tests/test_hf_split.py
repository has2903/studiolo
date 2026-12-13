"""GGUF divisi in più pezzi su Hugging Face: Ollama li rifiuta, Studiolo li scarica e li importa da solo."""
import hashlib
import http.server
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import fakes  # noqa: F401  (percorsi del progetto)
import models_mgr as M

P1, P2, PROJ = b"A" * 3_000_000, b"B" * 200_000, b"P" * 1000
FILES = {"Q4/m-Q4_K_M-00001-of-00002.gguf": P1, "Q4/m-Q4_K_M-00002-of-00002.gguf": P2,
         "Q8/m-Q8_0-00001-of-00002.gguf": b"x", "mmproj-F16.gguf": PROJ, "mmproj-F32.gguf": PROJ * 2}
sha = lambda b: hashlib.sha256(b).hexdigest()


class Fake(http.server.BaseHTTPRequestHandler):
    blobs, created, ranges = {}, [], []

    def log_message(self, *a):
        pass

    def _send(self, code, body=b"", ctype="application/json", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        d = self.path.rsplit("/", 1)[-1]
        self._send(200 if d in self.blobs else 404)

    def do_GET(self):
        if self.path.startswith("/api/models/"):
            tree = [{"type": "file", "path": p, "size": len(b), "lfs": {"oid": sha(b)}} for p, b in FILES.items()]
            return self._send(200, json.dumps(tree).encode())
        path = self.path.split("/resolve/main/", 1)[-1]
        body = FILES[path]
        rng = self.headers.get("Range")
        if rng:
            start = int(rng.split("=")[1].rstrip("-"))
            self.ranges.append((path, start))
            return self._send(206, body[start:], "application/octet-stream")
        self._send(200, body, "application/octet-stream")

    def do_POST(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/api/pull":
            return self._send(200, b'{"status":"pulling manifest"}\n{"error":"pull model manifest: 400: This repository '
                                   b'only contains sharded GGUF files."}\n')
        if self.path.startswith("/api/blobs/"):
            d = self.path.rsplit("/", 1)[-1]
            if "sha256:" + sha(data) != d:
                return self._send(400, b'{"error":"digest mismatch"}')
            self.blobs[d] = len(data)
            return self._send(201)
        if self.path == "/api/create":
            self.created.append(json.loads(data))
            return self._send(200, b'{"status":"success"}\n')
        self._send(404)


class HfSplitTest(unittest.TestCase):
    def setUp(self):
        Fake.blobs, Fake.created, Fake.ranges = {}, [], []
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{self.srv.server_port}"
        self.url = lambda p: base + p
        self.tmp = Path(tempfile.mkdtemp())
        self.patches = [mock.patch.object(M, "HF", base), mock.patch.object(M, "HF_IMPORT", self.tmp)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.srv.shutdown()
        self.srv.server_close()

    def test_finds_parts_and_projector(self):
        parts = M.hf_split_files("u/m-GGUF", "Q4_K_M")
        self.assertEqual([p["name"] for p in parts],
                         ["m-Q4_K_M-00001-of-00002.gguf", "m-Q4_K_M-00002-of-00002.gguf", "mmproj-F16.gguf"])
        with self.assertRaises(RuntimeError):         # Q8: manca un pezzo
            M.hf_split_files("u/m-GGUF", "Q8_0")

    def test_pull_falls_back_imports_and_resumes(self):
        seen = []
        stop = {"on": True}

        def prog(status, done, total):
            seen.append((status, done, total))

        # primo tentativo interrotto a metà del primo pezzo
        def should_stop():
            return stop["on"] and len(seen) > 0 and seen[-1][1] > 0
        self.assertFalse(M.pull(self.url, "hf.co/u/m-GGUF:Q4_K_M", prog, should_stop))
        partial = list(self.tmp.glob("*.part"))
        self.assertEqual(len(partial), 1)
        self.assertGreater(partial[0].stat().st_size, 0)
        self.assertFalse(Fake.created)
        # secondo tentativo: riprende con Range, carica i blob e crea il modello
        stop["on"] = False
        self.assertTrue(M.pull(self.url, "hf.co/u/m-GGUF:Q4_K_M", prog, should_stop))
        self.assertTrue(Fake.ranges and Fake.ranges[0][1] > 0)
        self.assertEqual(set(Fake.blobs), {"sha256:" + sha(b) for b in (P1, P2, PROJ)})
        self.assertEqual(Fake.created[-1]["model"], "hf.co/u/m-GGUF:Q4_K_M")
        self.assertEqual(sorted(Fake.created[-1]["files"]),
                         ["m-Q4_K_M-00001-of-00002.gguf", "m-Q4_K_M-00002-of-00002.gguf", "mmproj-F16.gguf"])
        self.assertFalse(list(self.tmp.glob("*.part")))      # pezzi temporanei cancellati
        total = len(P1) + len(P2) + len(PROJ)
        self.assertEqual(seen[-1][1:], (total, total))

    def test_existing_blobs_are_not_downloaded_again(self):
        Fake.blobs = {"sha256:" + sha(P1): len(P1), "sha256:" + sha(P2): len(P2)}
        self.assertTrue(M.pull(self.url, "hf.co/u/m-GGUF:Q4_K_M", lambda *a: None, lambda: False))
        self.assertEqual(Fake.ranges, [])
        self.assertEqual(len(Fake.created), 1)


if __name__ == "__main__":
    unittest.main()
