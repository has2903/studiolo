"""Lettura dei PDF su ogni sistema.

Con poppler (pdftotext, pdftoppm, pdfinfo: Linux, o installato a mano) si usa quello, che impagina meglio le
colonne. Altrimenti pypdfium2 (Windows, macOS: arriva con pip). Le funzioni sollevano PdfError con un tipo
("password", "invalid", "missing", "timeout") che l'app trasforma in un messaggio chiaro.
"""
import os
import re
import shutil
import subprocess
from pathlib import Path


class PdfError(Exception):
    def __init__(self, kind, detail=""):
        super().__init__(detail or kind)
        self.kind = kind


_POPPLER = {}


def _poppler(tool):
    """Il programma di poppler, se c'è. Non un pdftotext qualunque: quello di xpdf (che arriva con alcuni
    programmi su Windows) mette più righe del PDF su una riga sola."""
    # STUDIOLO_PDF=pdfium: prova la strada di Windows e macOS anche dove poppler c'è
    if os.environ.get("STUDIOLO_PDF") == "pdfium":
        return None
    if tool not in _POPPLER:
        path = shutil.which(tool)
        if path:
            try:
                r = subprocess.run([path, "-v"], capture_output=True, text=True, timeout=10)
                if "poppler" not in (r.stdout + r.stderr).lower():
                    path = None
            except (OSError, subprocess.TimeoutExpired):
                path = None
        _POPPLER[tool] = path
    return _POPPLER[tool]


def _pdfium():
    try:
        import pypdfium2
        return pypdfium2
    except ImportError:
        raise PdfError("missing", "né poppler-utils né pypdfium2 installati")


def _open(path):
    pdfium = _pdfium()
    try:
        return pdfium.PdfDocument(str(path))
    except pdfium.PdfiumError as e:
        if "password" in str(e).lower():
            raise PdfError("password", str(e))
        raise PdfError("invalid", str(e))


def info(path):
    """(pagine, titolo)"""
    if _poppler("pdfinfo"):
        r = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True, timeout=20)
        m = re.search(r"^Pages:\s+(\d+)", r.stdout, re.M)
        if not m:
            raise PdfError("password" if "password" in r.stderr.lower() else "invalid", r.stderr.strip())
        title = (re.search(r"^Title:\s+(.+)$", r.stdout, re.M) or [None, ""])[1].strip()
        return int(m.group(1)), title
    doc = _open(path)
    try:
        return len(doc), (doc.get_metadata_value("Title") or "").strip()
    finally:
        doc.close()


def text(path, first=None, last=None, layout=True):
    """Testo delle pagine first..last (da 1), separate da \\f come pdftotext. Se il PDF è un po' rovinato ma
    del testo esce, ritorna quello."""
    if _poppler("pdftotext"):
        argv = ["pdftotext", *(["-layout"] if layout else []), "-enc", "UTF-8"]
        if first:
            argv += ["-f", str(first)]
        if last:
            argv += ["-l", str(last)]
        try:
            r = subprocess.run(argv + [str(path), "-"], capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            raise PdfError("timeout")
        err = r.stderr.strip() if r.returncode else ""
        if err and "password" in err.lower():
            raise PdfError("password", err)
        if err and len(r.stdout.strip()) < 30:
            raise PdfError("invalid", err)
        return r.stdout
    doc = _open(path)
    try:
        n = len(doc)
        a, b = max(1, first or 1), min(n, last or n)
        out = []
        for i in range(a - 1, b):
            page = doc[i]
            tp = page.get_textpage()
            out.append(tp.get_text_range().replace("\r\n", "\n").replace("\r", "\n"))
            tp.close()
            page.close()
        return "\f".join(out) + ("\f" if out else "")
    finally:
        doc.close()


def render(path, page, dpi, out, fmt="png"):
    """Una pagina (da 1) come immagine nel file out."""
    out = Path(out)
    if _poppler("pdftoppm"):
        base = out.with_name(out.stem + "-tmp")
        kind = ["-png"] if fmt == "png" else ["-jpeg", "-jpegopt", "quality=80"]
        subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(dpi), *kind, "-singlefile",
                        str(path), str(base)], check=True, capture_output=True, timeout=60)
        Path(str(base) + (".png" if fmt == "png" else ".jpg")).replace(out)
        return out
    doc = _open(path)
    try:
        pg = doc[page - 1]
        img = pg.render(scale=dpi / 72).to_pil()
        img.convert("RGB").save(out, "PNG" if fmt == "png" else "JPEG", quality=80)
        pg.close()
        return out
    finally:
        doc.close()


def render_pages(path, dpi, last, folder):
    """Le prime `last` pagine come JPEG in folder (p-01.jpg, p-02.jpg…), in ordine."""
    folder = Path(folder)
    if _poppler("pdftoppm"):
        subprocess.run(["pdftoppm", "-r", str(dpi), "-l", str(last), "-jpeg", "-jpegopt", "quality=80",
                        str(path), str(folder / "p")], capture_output=True, timeout=180, check=True)
        return sorted(folder.glob("p*.jpg"))
    doc = _open(path)
    try:
        n = min(len(doc), last)
    finally:
        doc.close()
    return [render(path, i, dpi, folder / f"p-{i:03d}.jpg", fmt="jpg") for i in range(1, n + 1)]
