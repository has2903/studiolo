"""Le icone dell'estensione dal logo di Studiolo (icon.svg: quattro petali ruotati).
- media/logo.svg: il logo a colori, per la scheda e il pulsante sopra l'editor;
- media/studiolo.woff: lo stesso disegno come carattere di un font, perché la barra di stato di VS Code accetta solo
  icone di un font (a un colore).
Serve fontTools (c'è con matplotlib): ~/micromamba/envs/studiolo/bin/python vscode/make_icons.py"""
import math
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
# il petalo di icon.svg: M64 64 C 50 52, 46 22, 64 10 C 84 20, 82 48, 64 64 Z, ruotato di 20° + k·90°
PETAL = [(64, 64), (50, 52), (46, 22), (64, 10), (84, 20), (82, 48), (64, 64)]


def rot(p, deg, c=(64, 64)):
    a = math.radians(deg)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * math.cos(a) - y * math.sin(a), c[1] + x * math.sin(a) + y * math.cos(a))


def petals():
    for k in range(4):
        yield [rot(p, 20 + 90 * k) for p in PETAL]


def logo_svg():
    src = (ROOT / "icon.svg").read_text()
    (HERE / "media" / "logo.svg").write_text(src.replace('width="128" height="128"', 'width="16" height="16"'))


def font():
    em, pad = 1000, 40
    s = (em - 2 * pad) / 108       # il disegno occupa circa 10..118 del riquadro 128
    tx = lambda p: (round(pad + (p[0] - 10) * s), round(em - pad - (p[1] - 10) * s) - 120)   # y verso l'alto
    pen = T2CharStringPen(em, None)
    for pts in petals():
        q = [tx(p) for p in pts]
        pen.moveTo(q[0])
        pen.curveTo(q[1], q[2], q[3])
        pen.curveTo(q[4], q[5], q[6])
        pen.closePath()
    logo = pen.getCharString()
    blank = T2CharStringPen(em, None).getCharString()
    fb = FontBuilder(em, isTTF=False)
    fb.setupGlyphOrder([".notdef", "logo"])
    fb.setupCharacterMap({0xE001: "logo"})
    fb.setupCFF("StudioloIcons", {"FullName": "Studiolo Icons"}, {".notdef": blank, "logo": logo}, {})
    fb.setupHorizontalMetrics({".notdef": (em, 0), "logo": (em, 0)})
    fb.setupHorizontalHeader(ascent=880, descent=-120)
    fb.setupNameTable({"familyName": "Studiolo Icons", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=880, sTypoDescender=-120, usWinAscent=880, usWinDescent=120)
    fb.setupPost()
    fb.font.flavor = "woff"
    fb.save(str(HERE / "media" / "studiolo.woff"))


if __name__ == "__main__":
    logo_svg()
    font()
    print("ok")
