"""paint.py - the print on the panel (3x), into <Plugin>/chassis/.   STUDY=Summerz python kit/paint.py"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import geom as G  # noqa: E402
import gc_mark  # noqa: E402
sys.path.insert(0, str(G.DIR))
import art  # noqa: E402

T, L, S = G.L.THEME, G.L, 3
BANDS = {"blue": L.BLUE}


def font(size, kind="semi"):
    name = {"semi": "BarlowSemiCondensed-SemiBold.ttf", "medium": "BarlowSemiCondensed-Medium.ttf",
            "black": "TitilliumWeb-Black.ttf", "bold": "TitilliumWeb-Bold.ttf"}[kind]
    return ImageFont.truetype(str(HERE / "fonts" / name), int(round(size * S)))


def width(s, size, track=0.0, kind="semi"):
    f = font(size, kind)
    return sum(f.getlength(c) for c in s) / S + track * (len(s) - 1)


def text(d, x, y, s, size, fill, anchor="l", track=0.0, kind="semi"):
    f = font(size, kind)
    w = width(s, size, track, kind)
    cx = x - {"l": 0, "m": w / 2.0, "r": w}[anchor]
    for c in s:
        d.text((cx * S, y * S), c, font=f, fill=fill, anchor="lm")
        cx += f.getlength(c) / S + track
    return w


def rect(d, x0, y0, x1, y1, fill):
    d.rectangle([x0 * S, y0 * S, x1 * S - 1, y1 * S - 1], fill=fill)


def line(d, x0, y0, x1, y1, fill, w=1.5):
    d.line([x0 * S, y0 * S, x1 * S, y1 * S], fill=fill, width=int(round(w * S)))


def band(d, sections, y0, y1, names=True, foot=None):
    """the continuous coloured band with white condensed names, thin white lines between the sections and the same
    colours again as a thin band further down"""
    for name, x0, x1, colour in sections:
        rect(d, x0, y0, x1, y1, BANDS[colour])
        if names:
            text(d, (x0 + x1) / 2.0, (y0 + y1) / 2.0 - 0.5, name, 22, (255, 253, 246), "m", 0.8 if len(name) < 7 else 0.2)
        if foot:
            rect(d, x0, foot[0], x1, foot[1], BANDS[colour])
    for name, x0, x1, colour in sections[1:]:
        line(d, x0, y0, x0, foot[1] if foot else y1, T["line"], 1.6)


def stripes(d, x0, y0, x1, y1, pitch=7):
    """the fine blue pinstripes"""
    y = y0
    while y < y1:
        rect(d, x0, y, x1, y + 1, L.STRIPE)
        y += pitch


def head(d, title, x0, x1, y):
    """a section name in white on the stripes, the stripes cut out behind it"""
    w = width(title, 19, 1.6)
    rect(d, (x0 + x1 - w) / 2.0 - 6, y - 10, (x0 + x1 + w) / 2.0 + 6, y + 11, L.MATERIALS["panel"])
    text(d, (x0 + x1) / 2.0, y, title, 19, T["ink"], "m", 1.6)


def scale(d, x, y, r, bipolar, steps):
    r = r * G.PPU
    few = 2 <= steps <= 12
    n = steps if few else 11
    small = r < 30
    for i in range(n):
        a = math.radians(-G.SWEEP / 2.0 + G.SWEEP * i / (n - 1))
        major = i in (0, n - 1) or (n % 2 == 1 and i == n // 2) or few
        centre = bipolar and n % 2 == 1 and i == n // 2
        lo, hi = r + (3 if small else 5), r + ((9 if small else 13) if centre else (7.5 if small else 11.5) if major else (6 if small else 9))
        d.line([((x + q * math.sin(a)) * S, (y - q * math.cos(a)) * S) for q in (lo, hi)],
               fill=T["ink"] if major else T["soft"], width=int((2.6 if centre else 2.0 if major else 1.4) * S))


def strip(d, page):
    """page 1: the original's panel"""
    y0, y1 = L.STRIP
    stripes(d, L.CHEEK + 2, y0, 1244, y1, 6)
    line(d, L.CHEEK, y0 - 3, 1244, y0 - 3, T["line"], 1.4)
    line(d, L.CHEEK, y1 + 2, 1244, y1 + 2, T["line"], 1.4)
    for title, a, b in L.SECTIONS:
        x0, x1 = L.COL0 + L.COLW * a, L.COL0 + L.COLW * b
        head(d, title, x0, x1, L.TITLE_Y)
        if a:
            line(d, x0, y0, x0, y1, T["line"], 1.2)

    def cap(x, y, s, size=16):
        w = width(s, size, 0.4)
        rect(d, x - w / 2 - 4, y - 8, x + w / 2 + 4, y + 9, L.MATERIALS["panel"])
        text(d, x, y, s, size, T["ink"], "m", 0.4)

    for m in page.minis:
        x, y = m["at"]
        scale(d, x, y, G.MINI[0], m["pid"] in L.BIPOLAR, 11)
        cap(x, m["cap"], m["label"])
    head(d, "LOUDNESS ENVELOPE", L.COL0 + L.COLW * 13, L.COL0 + L.COLW * 17, 196)
    for k in page.keys.values():
        if "cap_y" not in k:
            continue
        x = (k["box"][0] + k["box"][2]) / 2.0
        cap(x, k["cap_y"] + (0 if k["cap_y"] > 30 else 2), k["name"], 15)
    text(d, L.HEAD_KEYS[0][2] - 36, 30, "KEYBOARD", 19, T["ink"], "r", 1.6)


def paint(page, ground, params, ids):
    im = ground.copy()
    d = ImageDraw.Draw(im)
    if page.compact:
        stripes(d, L.CHEEK, 46, 1244, 56, 4)
        rect(d, 40, 2, 372, 58, L.MATERIALS["panel"])
        art.outline_name(im, 48 * S, 2 * S, 56 * S)
        gc_mark.stamp(im, 1124 * S, 8 * S, 108 * S, T["ink"])
        d = ImageDraw.Draw(im)
        strip(d, page)
        heads = [(t, seg[0], seg[1], c) for t, c, seg, _ in page.columns]
        band(d, heads, *G.C_HEAD)
        for seg in G.C_EDGES[1:-1]:
            line(d, seg, G.C_HEAD[1], seg, 626, T["line"], 1.6)
        stripes(d, L.CHEEK, 620, 1244, 627, 3)
    else:
        stripes(d, L.CHEEK, 2, 1244, 12, 4)
        rect(d, 40, 14, 260, 62, L.MATERIALS["panel"])
        art.outline_name(im, 48 * S, 14 * S, 46 * S)
        d = ImageDraw.Draw(im)
        gc_mark.stamp(im, 1160 * S, 14 * S, 74 * S, T["ink"])
        d = ImageDraw.Draw(im)
        text(d, 272, G.HEADER_Y, page.d["sub"], 22, T["soft"], "l", 0.4, "medium")
        heads = [(t, seg[0], seg[1], c) for t, c, seg, _ in page.columns]
        for (x0, y0, x1, y1), title, colour in page.frames:
            heads.append((title, x0 - 6 if x0 > 700 else 640, 1244, colour))
        band(d, heads, *G.BAND, foot=G.FOOT)
    for c in page.cells:
        p = params[ids[c.pid]]
        if not c.switch:
            scale(d, *c.knob, c.radius, c.pid in L.BIPOLAR, len(p["choices"]))
        size, track = 22, 0.8
        room = c.box[2] - c.name[0] - 2
        while width(c.label, size, track) > room:
            size, track = size - 0.5, max(0.0, track - 0.3)
        assert size >= 20, (page.id, c.label, size)
        text(d, *c.name, c.label, size, T["ink"], "l", track)
    for x, y, lines in page.notes:
        for s in lines:
            strong = s.startswith("*")
            text(d, x, y, s.lstrip("*"), 22, T["ink"] if strong else T["soft"], "l", 1.0 if strong else 0.2, "semi" if strong else "medium")
            y += 30 if s else 14
    im.convert("RGB").save(G.CHASSIS / ("print_%s.png" % page.id.lower().replace(" ", "")))


if __name__ == "__main__":
    import json
    G.CHASSIS.mkdir(exist_ok=True)
    for old in G.CHASSIS.glob("key_*.png"):
        old.unlink()
    params = json.loads((G.DIR / "params.json").read_text(encoding="utf8"))["params"]
    ids = art.index(params)
    for n, page in enumerate(G.PAGES):
        paint(page, art.ground(S, n), params, ids)
    print("print:", G.NAME, len(G.PAGES), "pages")
