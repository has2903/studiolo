"""Strumenti esterni con MCP (Model Context Protocol): programmi che danno a gemma nuovi strumenti (calendario,
database, GitHub, un'app di casa…). Studiolo fa da client: avvia i server configurati e passa a gemma i loro
strumenti; ogni chiamata la conferma l'utente, tranne quelle che il server dichiara di sola lettura.

Configurazione nelle Impostazioni, nello stesso formato degli altri programmi che usano MCP:
    {"mcpServers": {"nome": {"command": "npx", "args": ["-y", "pacchetto"], "env": {...}},
                    "remoto": {"url": "https://…/mcp", "headers": {"Authorization": "Bearer …"}}}}
Un server si spegne con "disabled": true; con "trust": true le sue chiamate non chiedono conferma.

Trasporti: stdio (righe JSON-RPC) e HTTP «streamable» (POST con risposta JSON o eventi SSE).
"""
import json
import os
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request

import osutil

PROTOCOL = "2025-06-18"
CLIENT = {"name": "Studiolo", "version": "0.1"}


class McpError(Exception):
    pass


def parse_config(text):
    """Testo delle Impostazioni → {nome: config}. Accetta anche {nome: config} senza «mcpServers»."""
    if not str(text or "").strip():
        return {}
    try:
        data = json.loads(text)
    except ValueError as e:
        raise McpError(f"JSON non valido: {e}") from None
    if not isinstance(data, dict):
        raise McpError("serve un oggetto JSON")
    servers = data.get("mcpServers", data)
    out = {}
    for name, cfg in servers.items():
        if not isinstance(cfg, dict) or not (cfg.get("command") or cfg.get("url")):
            raise McpError(f"«{name}»: serve «command» (programma da avviare) o «url»")
        out[str(name)] = cfg
    return out


def tool_name(server, tool):
    """Nome per gemma: server_strumento, solo lettere, cifre, _ e -, al massimo 64 caratteri."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", f"{server}_{tool}")[:64]


class StdioServer:
    def __init__(self, name, cfg, log=lambda s: None):
        self.name, self.cfg, self.log = name, cfg, log
        self.proc, self.next_id, self.pending, self.lock = None, 0, {}, threading.Lock()

    def start(self):
        cmd = self.cfg["command"]
        exe = shutil.which(cmd) or cmd
        env = dict(os.environ, **{k: str(v) for k, v in (self.cfg.get("env") or {}).items()})
        try:
            self.proc = subprocess.Popen([exe] + [str(a) for a in self.cfg.get("args") or []], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
                                         cwd=self.cfg.get("cwd") or None, **osutil.group_kwargs())
        except OSError as e:
            raise McpError(f"impossibile avviare «{cmd}»: {e.strerror or e}") from None
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._drain, daemon=True).start()

    def _drain(self):
        for line in self.proc.stderr:
            self.log(f"[{self.name}] " + line.decode(errors="replace").rstrip())

    def _read(self):
        for line in self.proc.stdout:
            try:
                msg = json.loads(line)
            except ValueError:
                continue                              # righe non JSON (alcuni server stampano messaggi)
            if isinstance(msg, dict) and "id" in msg and ("result" in msg or "error" in msg):
                slot = self.pending.get(msg["id"])
                if slot:
                    slot["msg"] = msg
                    slot["ev"].set()
            elif isinstance(msg, dict) and msg.get("method") == "ping" and "id" in msg:
                self._write({"jsonrpc": "2.0", "id": msg["id"], "result": {}})
        for slot in list(self.pending.values()):        # il server è uscito: chi aspetta non aspetta per sempre
            slot["ev"].set()

    def _write(self, obj):
        try:
            self.proc.stdin.write((json.dumps(obj) + "\n").encode())
            self.proc.stdin.flush()
        except (OSError, ValueError) as e:
            raise McpError(f"«{self.name}» non risponde ({e})") from None

    def request(self, method, params=None, timeout=60):
        with self.lock:
            self.next_id += 1
            rid = self.next_id
        slot = {"ev": threading.Event(), "msg": None}
        self.pending[rid] = slot
        try:
            self._write({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
            if not slot["ev"].wait(timeout):
                raise McpError(f"«{self.name}»: nessuna risposta in {int(timeout)} s")
        finally:
            self.pending.pop(rid, None)
        msg = slot["msg"]
        if msg is None:
            raise McpError(f"«{self.name}» si è chiuso" + (f" (codice {self.proc.poll()})" if self.proc.poll() is not None else ""))
        if "error" in msg:
            raise McpError(str(msg["error"].get("message") or msg["error"]))
        return msg.get("result") or {}

    def notify(self, method, params=None):
        self._write({"jsonrpc": "2.0", "method": method, "params": params or {}})

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        if self.alive():
            try:
                self.proc.stdin.close()
                self.proc.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                osutil.kill_tree(self.proc.pid, hard=True)
        if self.proc is not None:
            for f in (self.proc.stdout, self.proc.stderr):
                try:
                    f.close()
                except (OSError, ValueError):
                    pass


class HttpServer:
    def __init__(self, name, cfg, log=lambda s: None):
        self.name, self.cfg, self.log = name, cfg, log
        self.session, self.next_id = None, 0

    def start(self):
        pass

    def _post(self, obj, timeout):
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                   "MCP-Protocol-Version": PROTOCOL, **{k: str(v) for k, v in (self.cfg.get("headers") or {}).items()}}
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        req = urllib.request.Request(self.cfg["url"], data=json.dumps(obj).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                self.session = r.headers.get("Mcp-Session-Id") or self.session
                body = r.read().decode(errors="replace")
                ctype = r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            raise McpError(f"«{self.name}»: HTTP {e.code} {e.read().decode(errors='replace')[:200]}") from None
        except (urllib.error.URLError, OSError) as e:
            raise McpError(f"«{self.name}» non raggiungibile: {getattr(e, 'reason', e)}") from None
        if "id" not in obj or not body.strip():
            return None
        if "text/event-stream" in ctype:
            for block in body.split("\n\n"):
                data = "\n".join(x[5:].strip() for x in block.splitlines() if x.startswith("data:"))
                if data:
                    msg = json.loads(data)
                    if msg.get("id") == obj["id"]:
                        return msg
            raise McpError(f"«{self.name}»: risposta mancante")
        return json.loads(body)

    def request(self, method, params=None, timeout=60):
        self.next_id += 1
        msg = self._post({"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params or {}}, timeout)
        if "error" in msg:
            raise McpError(str(msg["error"].get("message") or msg["error"]))
        return msg.get("result") or {}

    def notify(self, method, params=None):
        self._post({"jsonrpc": "2.0", "method": method, "params": params or {}}, 30)

    def alive(self):
        return self.session is not None or self.next_id > 0

    def stop(self):
        self.session = None


def result_text(result, limit=30000):
    """Il contenuto di una risposta tools/call in testo per gemma (le immagini si contano e basta)."""
    parts, images = [], 0
    for c in result.get("content") or []:
        if c.get("type") == "text":
            parts.append(c.get("text", ""))
        elif c.get("type") == "image":
            images += 1
        elif c.get("type") == "resource":
            r = c.get("resource") or {}
            parts.append(r.get("text") or f"[risorsa {r.get('uri', '')}]")
        elif c.get("type") == "resource_link":
            parts.append(f"[{c.get('name') or ''} {c.get('uri', '')}]")
    if not parts and result.get("structuredContent") is not None:
        parts.append(json.dumps(result["structuredContent"], ensure_ascii=False, indent=1))
    text = "\n".join(parts) or "(nessun contenuto)"
    if images:
        text += f"\n[{images} immagine/i nella risposta, non mostrate]"
    if len(text) > limit:
        text = text[:limit // 2] + "\n…[risposta troncata]…\n" + text[-limit // 3:]
    return text


class Manager:
    """I server configurati: avviati alla prima chat che li usa, tenuti accesi, rifatti se la configurazione cambia."""

    def __init__(self, log=lambda s: None):
        self.log, self.servers, self.tools, self.config, self.errors = log, {}, {}, {}, {}
        self.lock = threading.Lock()

    def configure(self, servers):
        with self.lock:
            if servers == self.config:
                return
            self.stop_all()
            self.config = {k: v for k, v in servers.items()}

    def _connect(self, name, cfg):
        srv = (HttpServer if cfg.get("url") else StdioServer)(name, cfg, self.log)
        srv.start()
        try:
            srv.request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": CLIENT},
                        timeout=float(cfg.get("timeout", 60)))
            srv.notify("notifications/initialized")
            tools, cursor = [], None
            while True:
                res = srv.request("tools/list", {"cursor": cursor} if cursor else {})
                tools += res.get("tools") or []
                cursor = res.get("nextCursor")
                if not cursor:
                    break
        except Exception:
            srv.stop()
            raise
        return srv, tools

    def ensure(self):
        """Avvia i server non ancora accesi. Ritorna gli strumenti per gemma (formato Ollama)."""
        with self.lock:
            for name, cfg in self.config.items():
                if cfg.get("disabled") or (name in self.servers and self.servers[name].alive()):
                    continue
                try:
                    srv, tools = self._connect(name, cfg)
                except McpError as e:
                    self.errors[name] = str(e)
                    self.log(f"[{name}] {e}")
                    continue
                self.errors.pop(name, None)
                self.servers[name] = srv
                for k in [k for k, v in self.tools.items() if v["server"] == name]:
                    del self.tools[k]
                for t in tools:
                    self.tools[tool_name(name, t["name"])] = {"server": name, "tool": t}
            return [self.ollama_tool(k, v) for k, v in self.tools.items() if v["server"] in self.servers]

    @staticmethod
    def ollama_tool(key, entry):
        t = entry["tool"]
        schema = t.get("inputSchema") or {"type": "object", "properties": {}}
        desc = (t.get("description") or t.get("title") or t["name"]).strip()
        return {"type": "function", "function": {
            "name": key, "description": f"[{entry['server']}] {desc}"[:1500], "parameters": schema}}

    def needs_approval(self, key):
        e = self.tools.get(key)
        if not e:
            return True
        if self.config.get(e["server"], {}).get("trust"):
            return False
        ann = e["tool"].get("annotations") or {}
        return not ann.get("readOnlyHint")

    def call(self, key, args, timeout=180):
        e = self.tools.get(key)
        if not e:
            raise McpError(f"strumento sconosciuto: {key}")
        srv = self.servers.get(e["server"])
        if not srv or not srv.alive():
            raise McpError(f"«{e['server']}» non è acceso")
        res = srv.request("tools/call", {"name": e["tool"]["name"], "arguments": args or {}}, timeout=timeout)
        return result_text(res), bool(res.get("isError"))

    def test(self, servers):
        """Per il pulsante Prova: avvia ognuno, elenca gli strumenti, spegne. {nome: {"tools": [...]} o {"error": …}}."""
        out = {}
        for name, cfg in servers.items():
            try:
                srv, tools = self._connect(name, cfg)
                srv.stop()
                out[name] = {"tools": [{"name": t["name"], "description": (t.get("description") or "")[:200],
                                        "readonly": bool((t.get("annotations") or {}).get("readOnlyHint"))} for t in tools]}
            except McpError as e:
                out[name] = {"error": str(e)}
        return out

    def stop_all(self):
        for s in self.servers.values():
            s.stop()
        self.servers, self.tools = {}, {}
