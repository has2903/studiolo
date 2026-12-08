"""Il "motore" che risponde: Ollama (quello dell'app, o uno già acceso) oppure un server compatibile con l'API di
OpenAI (LM Studio, llama.cpp server, Jan, vLLM, LocalAI…).

Il resto dell'app parla sempre "Ollama": richieste come quelle di /api/chat e risposte a pezzi come quelle di Ollama
({"message": {"content", "thinking", "tool_calls"}, "done", eval_count…}). Per un server OpenAI questo modulo traduce
all'andata (messaggi, immagini, strumenti, schema JSON, opzioni) e al ritorno (stream SSE, ragionamento, tool_calls a
pezzi, conteggio dei token)."""
import json
import urllib.error
import urllib.request

# server noti: nome mostrato, indirizzo predefinito dell'API compatibile con OpenAI
PRESETS = {
    "lmstudio": ("LM Studio", "http://127.0.0.1:1234/v1"),
    "llamacpp": ("llama.cpp server", "http://127.0.0.1:8080/v1"),
    "jan": ("Jan", "http://127.0.0.1:1337/v1"),
    "vllm": ("vLLM", "http://127.0.0.1:8000/v1"),
    "ollama-openai": ("Ollama (API OpenAI)", "http://127.0.0.1:11434/v1"),
}


def is_openai(settings):
    return settings.get("backend", "ollama") == "openai"


# ---------- Ollama ----------
class _OllamaResponse:
    """Risposta di /api/chat: si legge a righe JSON (stream) o tutta insieme."""

    def __init__(self, resp, stream):
        self.resp, self.stream = resp, stream

    def __iter__(self):
        if not self.stream:
            yield json.load(self.resp)
            return
        for line in self.resp:
            if line.strip():
                yield json.loads(line)

    def close(self):
        self.resp.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# ---------- OpenAI: richiesta ----------
def to_openai(body):
    """Corpo di /api/chat (Ollama) → corpo di /v1/chat/completions."""
    msgs, pending = [], []          # pending: id delle chiamate a strumenti in attesa del risultato, in ordine
    n = 0
    for m in body.get("messages", []):
        role = m.get("role")
        if role == "tool":
            name = m.get("tool_name") or m.get("name") or ""
            k = next((i for i, (cid, cname) in enumerate(pending) if cname == name), 0 if pending else None)
            cid = pending.pop(k)[0] if k is not None else f"call_{n}"
            msgs.append({"role": "tool", "tool_call_id": cid, "content": str(m.get("content", ""))})
            continue
        out = {"role": role}
        content = m.get("content", "")
        if m.get("images"):
            parts = [{"type": "text", "text": content}] if content else []
            parts += [{"type": "image_url", "image_url": {"url": img if str(img).startswith("data:") else f"data:image/png;base64,{img}"}}
                      for img in m["images"]]
            out["content"] = parts
        else:
            out["content"] = content
        if role == "assistant" and m.get("tool_calls"):
            calls = []
            for c in m["tool_calls"]:
                fn = c.get("function", {})
                cid = c.get("id") or f"call_{n}"
                n += 1
                args = fn.get("arguments", {})
                calls.append({"id": cid, "type": "function",
                              "function": {"name": fn.get("name", ""), "arguments": args if isinstance(args, str) else json.dumps(args, ensure_ascii=False)}})
                pending.append((cid, fn.get("name", "")))
            out["tool_calls"] = calls
            if not content:
                out["content"] = None
        msgs.append(out)
    o = body.get("options") or {}
    req = {"model": body["model"], "messages": msgs, "stream": bool(body.get("stream", True))}
    if req["stream"]:
        req["stream_options"] = {"include_usage": True}
    for a, b in (("temperature", "temperature"), ("top_p", "top_p"), ("top_k", "top_k"), ("seed", "seed"),
                 ("repeat_penalty", "repeat_penalty"), ("min_p", "min_p")):
        if o.get(a) is not None:
            req[b] = o[a]
    if o.get("num_predict") and int(o["num_predict"]) > 0:
        req["max_tokens"] = int(o["num_predict"])
    if body.get("tools"):
        req["tools"] = body["tools"]
    fmt = body.get("format")
    if isinstance(fmt, dict):
        req["response_format"] = {"type": "json_schema", "json_schema": {"name": "risposta", "schema": fmt, "strict": False}}
    elif fmt == "json":
        req["response_format"] = {"type": "json_object"}
    if body.get("think") is False:
        # llama.cpp e i modelli con ragionamento (Qwen3, gemma…) lo spengono così; gli altri server lo ignorano
        req["chat_template_kwargs"] = {"enable_thinking": False}
    return req


# ---------- OpenAI: risposta ----------
class _OpenAIResponse:
    """Stream SSE di /v1/chat/completions, restituito a pezzi nel formato di Ollama."""

    def __init__(self, resp, stream):
        self.resp, self.stream = resp, stream

    def __iter__(self):
        if not self.stream:
            d = json.load(self.resp)
            ch = (d.get("choices") or [{}])[0].get("message", {})
            yield {"message": {"content": ch.get("content") or "", "thinking": _reasoning(ch),
                               "tool_calls": _calls(ch.get("tool_calls"))}, "done": True, **_usage(d)}
            return
        calls, usage = {}, {}
        for raw in self.resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            d = json.loads(data)
            if d.get("error"):
                raise RuntimeError(d["error"].get("message") if isinstance(d["error"], dict) else d["error"])
            if d.get("usage"):
                usage = _usage(d)
            for ch in d.get("choices") or []:
                delta = ch.get("delta") or {}
                for c in delta.get("tool_calls") or []:          # gli argomenti arrivano a pezzi, per indice
                    acc = calls.setdefault(c.get("index", len(calls)), {"id": "", "name": "", "arguments": ""})
                    acc["id"] = c.get("id") or acc["id"]
                    fn = c.get("function") or {}
                    acc["name"] += fn.get("name") or ""
                    acc["arguments"] += fn.get("arguments") or ""
                content, thinking = delta.get("content") or "", _reasoning(delta)
                if content or thinking:
                    yield {"message": {"content": content, "thinking": thinking}, "done": False}
        tool_calls = _calls([{"id": c["id"], "function": {"name": c["name"], "arguments": c["arguments"]}}
                             for _, c in sorted(calls.items())])
        yield {"message": {"content": "", "tool_calls": tool_calls}, "done": True, **usage}

    def close(self):
        self.resp.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _reasoning(d):
    return d.get("reasoning_content") or d.get("reasoning") or ""


def _calls(raw):
    out = []
    for c in raw or []:
        fn = c.get("function") or {}
        args = fn.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except ValueError:
                args = {"code": args}
        out.append({"id": c.get("id") or "", "function": {"name": fn.get("name", ""), "arguments": args}})
    return out


def _usage(d):
    u = d.get("usage") or {}
    return {"prompt_eval_count": u.get("prompt_tokens"), "eval_count": u.get("completion_tokens")} if u else {}


# ---------- il motore scelto nelle impostazioni ----------
class Backend:
    def __init__(self, settings, engine):
        self.settings, self.engine = settings, engine

    @property
    def openai(self):
        return is_openai(self.settings)

    def base(self):
        return str(self.settings.get("openai_url") or PRESETS["lmstudio"][1]).rstrip("/")

    def _req(self, url, data=None, method=None):
        h = {"Content-Type": "application/json"}
        key = str(self.settings.get("openai_key") or "").strip()
        if self.openai and key:
            h["Authorization"] = f"Bearer {key}"
        return urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=h, method=method)

    def _get(self, url, timeout=5):
        with urllib.request.urlopen(self._req(url), timeout=timeout) as r:
            return json.load(r)

    def name(self):
        if not self.openai:
            return "Ollama"
        url = self.base()
        return next((label for label, u in PRESETS.values() if u.rstrip("/") == url), url)

    def ensure(self):
        """(ok, testo): Ollama si avvia se serve; un server OpenAI deve essere già acceso (lo gestisce l'utente)."""
        if not self.openai:
            return self.engine.ensure()
        try:
            n = len(self.models())
            return True, f"{self.name()} · {n} " + ("modello" if n == 1 else "modelli")
        except Exception as e:
            return False, f"{self.name()} non risponde ({self.base()}): {_short(e)}"

    def models(self):
        if not self.openai:
            return sorted(m["name"] for m in self._get(self.engine.url("/api/tags")).get("models", []))
        return sorted(m["id"] for m in self._get(self.base() + "/models").get("data", []))

    def chat(self, body, timeout=600):
        """Apre una richiesta di chat (formato Ollama). Si itera a pezzi nel formato di Ollama; close() la interrompe."""
        stream = bool(body.get("stream", True))
        if not self.openai:
            resp = urllib.request.urlopen(self._req(self.engine.url("/api/chat"), body), timeout=timeout)
            return _OllamaResponse(resp, stream)
        try:
            resp = urllib.request.urlopen(self._req(self.base() + "/chat/completions", to_openai(body)), timeout=timeout)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{self.name()}: HTTP {e.code} {_body(e)}") from None
        return _OpenAIResponse(resp, stream)

    def chat_once(self, body, timeout=600):
        """Risposta intera (stream=False): il dizionario finale nel formato di Ollama."""
        with self.chat({**body, "stream": False}, timeout) as r:
            return next(iter(r))

    def embed(self, model, texts, timeout=300):
        if not self.openai:
            with urllib.request.urlopen(self._req(self.engine.url("/api/embed"), {"model": model, "input": texts, "keep_alive": "2m"}),
                                        timeout=timeout) as r:
                return json.load(r)["embeddings"]
        with urllib.request.urlopen(self._req(self.base() + "/embeddings", {"model": model, "input": texts}), timeout=timeout) as r:
            data = json.load(r)["data"]
        return [d["embedding"] for d in sorted(data, key=lambda d: d.get("index", 0))]


def _body(e):
    try:
        return e.read().decode("utf-8", "replace")[:300]
    except Exception:
        return ""


def _short(e):
    r = getattr(e, "reason", None)
    return str(r or e)[:120]
