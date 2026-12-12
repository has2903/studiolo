"""Controlla la modalità per l'estensione di VS Code: «Studiolo --vscode» parla a righe JSON su stdin/stdout.
Uso: python packaging/smoke_vscode.py <comando…>   es. dist/Studiolo/Studiolo.exe  oppure  python studiolo.py"""
import json
import subprocess
import sys
import threading
import time

cmd = sys.argv[1:] + ["--vscode"]
p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
lines = []
threading.Thread(target=lambda: [lines.append(x) for x in p.stdout], daemon=True).start()
threading.Thread(target=lambda: [sys.stderr.write("  | " + x) for x in p.stderr], daemon=True).start()
p.stdin.write(json.dumps({"t": "msg", "s": json.dumps({"op": "model_status"})}) + "\n")
p.stdin.flush()
end = time.time() + 180
ready = status = False
while time.time() < end and not (ready and status):
    for x in list(lines):
        try:
            m = json.loads(x)
        except ValueError:
            sys.exit(f"riga non JSON su stdout: {x!r}")
        ready |= m.get("t") == "ready"
        status |= m.get("t") == "js" and "model_status" in m.get("js", "")
    if p.poll() is not None:
        break
    time.sleep(0.3)
p.stdin.close()
try:
    p.wait(timeout=30)
except subprocess.TimeoutExpired:
    p.kill()
    sys.exit("non esce quando VS Code chiude stdin")
if not (ready and status):
    sys.exit(f"protocollo incompleto: ready={ready} model_status={status}; stdout={lines[:5]}")
print("--vscode ok:", len(lines), "righe")
