"""La cartella dei dati spiegata: quanto occupa ogni parte e quali allegati usa ogni chat.

Serve alla scheda «🗂 Dati» delle Impostazioni e a «elimina chat»: un allegato che nessuna chat nomina più si può
mettere nel cestino senza rompere niente.
"""
import json
import time
from pathlib import Path

# le parti della cartella dei dati, nell'ordine in cui le mostriamo
PARTS = [
    ("chats", "Chat", "Una chat per file: data, titolo e [codice] nel nome.", "chat"),
    ("files", "Allegati", "Copie dei file allegati (PDF, Word, Excel…): una cartella per allegato.", "items"),
    ("docs", "Documenti letti a pagine", "Il testo dei PDF e dei file lunghi, diviso in pagine per il modello.", "items"),
    ("outputs", "File creati dal modello", "Grafici, tabelle e file prodotti eseguendo codice.", "items"),
    ("images", "Immagini generate", "Le immagini disegnate da Studiolo.", "items"),
    ("notes_index.json", "Indice degli appunti", "Per cercare negli appunti. Se lo togli si ricostruisce (qualche minuto).", "rebuild"),
    ("notes_vectors.bin", "Indice degli appunti (significato)", "Come sopra, per cercare per significato.", "rebuild"),
    ("ollama.log", "Registro del motore", "Solo per capire gli errori del motore. Si può togliere.", "log"),
    ("settings.json", "Impostazioni", "Da non togliere.", "keep"),
    ("memories.json", "Ricordi", "Quello che il modello sa di te. Da non togliere.", "keep"),
    ("groups.json", "Categorie delle chat", "Da non togliere.", "keep"),
]
ITEM_DIRS = ("files", "docs", "outputs", "images")


def size_of(p: Path) -> int:
    try:
        if p.is_file():
            return p.stat().st_size
        return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    except OSError:
        return 0


def _chats(data: Path):
    """[(id, titolo, testo della chat)]: il testo serve per vedere quali allegati nomina."""
    out = []
    for f in sorted((data / "chats").glob("*.json")):
        try:
            c = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        text = json.dumps(c, ensure_ascii=False).replace("\\\\", "/")
        out.append((c.get("id", f.stem), c.get("title") or "Chat", text))
    return out


def _token(kind, p: Path):
    """Come una chat nomina l'oggetto: il percorso per allegati e file, il codice per i documenti."""
    return p.stem if kind == "docs" else f"{kind}/{p.name}"


def items(data: Path, chats=None):
    """Tutto quello che c'è in files/, docs/, outputs/, images/, con le chat che lo usano."""
    chats = _chats(data) if chats is None else chats
    out = []
    for kind in ITEM_DIRS:
        d = data / kind
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if p.name.startswith(".") or p.suffix == ".tmp":
                continue
            tok = _token(kind, p)
            inside = [f.name for f in p.iterdir()][:3] if p.is_dir() else []
            label = p.name
            if kind == "docs":
                try:
                    label = json.loads(p.read_text()).get("name") or p.name
                except (OSError, ValueError):
                    pass
            try:
                mtime = p.stat().st_mtime
            except OSError:
                mtime = 0
            out.append({
                "kind": kind, "path": str(p), "name": label, "folder": p.name, "inside": inside,
                "size": size_of(p), "date": mtime,
                "chats": [{"id": cid, "title": title} for cid, title, text in chats if tok in text],
            })
    return out


def info(data: Path):
    """Le parti con il loro spazio, e gli oggetti con le chat che li usano."""
    chats = _chats(data)
    its = items(data, chats)
    parts = []
    for key, label, desc, how in PARTS:
        p = data / key
        if not p.exists():
            continue
        part = {"key": key, "label": label, "desc": desc, "how": how, "path": str(p), "size": size_of(p)}
        if how == "items":
            mine = [i for i in its if i["kind"] == key]
            part["count"] = len(mine)
            part["unused"] = sum(1 for i in mine if not i["chats"])
            part["unused_size"] = sum(i["size"] for i in mine if not i["chats"])
        elif how == "chat":
            part["count"] = len(chats)
        parts.append(part)
    known = {k for k, *_ in PARTS}
    other = [p for p in data.iterdir() if p.name not in known and not p.name.startswith(".")] if data.is_dir() else []
    if other:
        parts.append({"key": "_other", "label": "Altro", "desc": ", ".join(sorted(p.name for p in other))[:200],
                      "how": "keep", "path": str(data), "size": sum(size_of(p) for p in other)})
    return {"folder": str(data), "total": size_of(data), "parts": parts, "items": its, "time": time.time()}


def only_used_by(data: Path, chat_id):
    """Gli oggetti che nomina solo questa chat: eliminandola restano lì senza servire a nessuno."""
    return [i for i in items(data) if i["chats"] and all(c["id"] == chat_id for c in i["chats"])]


def removable(data: Path, path) -> Path | None:
    """Il percorso, se è davvero un oggetto o un file da togliere della cartella dei dati (mai altro)."""
    p = Path(path).resolve()
    data = data.resolve()
    if p.parent.parent == data and p.parent.name in ITEM_DIRS:
        return p
    if p.parent == data and p.name in {k for k, _, _, how in PARTS if how in ("rebuild", "log")}:
        return p
    return None
