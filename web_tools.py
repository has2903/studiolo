"""Accesso a internet per gemma: ricerca (DuckDuckGo, versione HTML, senza chiave) e lettura di pagine.

Si usa solo quando l'interruttore "Internet" è acceso. Nessuna libreria esterna.
"""
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

UA = "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"
SEARCH_URL = "https://html.duckduckgo.com/html/"
MAX_PAGE_BYTES = 3_000_000
MAX_PAGE_CHARS = 12_000


def _clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def _real_url(href):
    # i link di DuckDuckGo a volte passano da /l/?uddg=<url vero>
    if href.startswith("//"):
        href = "https:" + href
    q = urllib.parse.urlparse(href)
    if "duckduckgo.com" in q.netloc and q.path.startswith("/l/"):
        u = urllib.parse.parse_qs(q.query).get("uddg")
        if u:
            return u[0]
    return href


OLLAMA_SEARCH = "https://ollama.com/api/web_search"


def _ollama_search(query, key, k, timeout):
    """API ufficiale di Ollama (serve una chiave gratuita del proprio account ollama.com)."""
    req = urllib.request.Request(OLLAMA_SEARCH, data=json.dumps({"query": query, "max_results": k}).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        res = json.load(r).get("results", [])
    return [{"title": x.get("title") or x.get("url", ""), "url": x.get("url", ""),
             "snippet": re.sub(r"\s+", " ", x.get("content") or "")[:400]} for x in res[:k]]


TAVILY_SEARCH = "https://api.tavily.com/search"


def _tavily_search(query, key, k, timeout):
    """Tavily: 1000 crediti gratuiti al mese (una ricerca base = 1 credito), chiave che inizia con tvly-."""
    req = urllib.request.Request(TAVILY_SEARCH, data=json.dumps(
        {"query": query, "max_results": k, "search_depth": "basic"}).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        res = json.load(r).get("results", [])
    return [{"title": x.get("title") or x.get("url", ""), "url": x.get("url", ""),
             "snippet": re.sub(r"\s+", " ", x.get("content") or "")[:400]} for x in res[:k]]


TAVILY_USAGE = "https://api.tavily.com/usage"


def tavily_usage(key, timeout=10):
    """Crediti del mese per la chiave Tavily: {"used", "limit", "left"} (limit/left None se senza limite).
    Una ricerca base costa 1 credito. Si legge il limite della chiave, se c'è, altrimenti quello del piano."""
    req = urllib.request.Request(TAVILY_USAGE, headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    k, acc = d.get("key") or {}, d.get("account") or {}
    if k.get("limit") is not None:
        used, limit = k.get("usage") or 0, k["limit"]
    else:
        used, limit = acc.get("plan_usage", k.get("usage") or 0) or 0, acc.get("plan_limit")
        if acc.get("paygo_limit"):
            limit = (limit or 0) + acc["paygo_limit"]
            used += acc.get("paygo_usage") or 0
    left = None if limit is None else max(0, int(limit) - int(used))
    return {"used": int(used), "limit": None if limit is None else int(limit), "left": left, "plan": acc.get("current_plan") or ""}


SEARXNG_URL = "http://127.0.0.1:8888"


def _searxng_search(query, k, timeout, base=SEARXNG_URL):
    """SearXNG sul PC (container podman 'searxng', vedi README): metamotore gratuito, senza chiave."""
    url = base.rstrip("/") + "/search?" + urllib.parse.urlencode({"q": query, "format": "json"})
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
        res = json.load(r).get("results", [])
    return [{"title": x.get("title") or x.get("url", ""), "url": x.get("url", ""),
             "snippet": re.sub(r"\s+", " ", x.get("content") or "")[:400]} for x in res[:k]]


def search(query, k=6, timeout=15, key="", searxng=SEARXNG_URL):
    """Ritorna (risultati [{title, url, snippet}], motore usato).

    Ordine: chiave Tavily (tvly-...) od Ollama → SearXNG locale → DuckDuckGo. Se un motore fallisce
    (crediti finiti, chiave sbagliata, SearXNG spento) si passa al successivo."""
    key = (key or "").strip()
    errors = []
    if key:
        name = "Tavily" if key.startswith("tvly-") else "Ollama"
        try:
            res = (_tavily_search if name == "Tavily" else _ollama_search)(query, key, k, timeout)
            if res:
                return res, name
        except Exception as e:
            errors.append(f"{name}: {e}")
    if searxng:
        try:
            res = _searxng_search(query, k, timeout, searxng)
            if res:
                return res, "SearXNG"
        except Exception as e:
            errors.append(f"SearXNG: {e}")
    try:
        return _ddg_search(query, k, timeout), "DuckDuckGo"
    except Exception as e:
        errors.append(f"DuckDuckGo: {e}")
        raise RuntimeError("; ".join(errors)) from None


def _ddg_search(query, k, timeout):
    data = urllib.parse.urlencode({"q": query, "kl": "it-it"}).encode()
    req = urllib.request.Request(SEARCH_URL, data=data, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        page = r.read().decode("utf-8", errors="replace")
    if "anomaly" in page and "result__a" not in page:
        raise RuntimeError("verifica anti-robot (troppe ricerche ravvicinate)")
    out = []
    for block in re.split(r'<div class="result results_links', page)[1:]:
        a = re.search(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not a or "result--ad" in block[:200]:
            continue
        sn = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', block, re.S)
        out.append({"title": _clean(a.group(2)), "url": _real_url(html.unescape(a.group(1))),
                    "snippet": _clean(sn.group(1)) if sn else ""})
        if len(out) >= k:
            break
    return out


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "form", "iframe", "template", "button"}
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "pre",
             "table", "ul", "ol", "blockquote", "dd", "dt"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.skip, self.title, self._in_title = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag == "title":
            self._in_title = True
        if tag in self.BLOCK:
            self.parts.append("\n")
        if tag in ("td", "th"):
            self.parts.append(" | ")
        if tag in ("h1", "h2", "h3") and not self.skip:
            self.parts.append("## ")
        if tag == "li" and not self.skip:
            self.parts.append("- ")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        elif tag == "title":
            self._in_title = False
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.parts.append(data if data.strip() else " ")


def fetch(url, timeout=20, max_chars=MAX_PAGE_CHARS):
    """Ritorna (titolo, testo leggibile, url finale). Solleva un'eccezione se non è una pagina di testo."""
    if not re.match(r"https?://", url):
        url = "https://" + url
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "it,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        ctype = r.headers.get("Content-Type", "")
        raw = r.read(MAX_PAGE_BYTES)
        final = r.geturl()
        charset = r.headers.get_content_charset() or "utf-8"
    if "pdf" in ctype:
        raise RuntimeError("è un PDF: scaricalo e allegalo con 📎 per leggerlo")
    if ctype and not any(t in ctype for t in ("html", "text", "json", "xml")):
        raise RuntimeError(f"contenuto non testuale ({ctype.split(';')[0]})")
    text = raw.decode(charset, errors="replace")
    if "html" not in ctype and not text.lstrip().startswith("<"):
        return final, text[:max_chars], final
    p = _Text()
    p.feed(text)
    body = "".join(p.parts)
    body = re.sub(r"[ \t\r\f\v]+", " ", body)
    body = re.sub(r"\n\s*\n+", "\n\n", body).strip()
    if len(body) > max_chars:
        body = body[:max_chars] + "\n...[pagina troncata]"
    return _clean(p.title) or final, body, final
