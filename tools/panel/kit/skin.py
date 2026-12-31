"""skin.py - the live skin over the baked plates, and its pictures.   STUDY=Morsez python kit/skin.py
Writes <Plugin>/skins/ (TUI.json, Q-Links.json, PNGs) and <Plugin>/preview/. Nothing outside this folder is touched."""
import json
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sdk = Path(os.getenv("MPC_SDK", HERE.parents[2]))
sys.path.insert(0, str(sdk / "tools"))
import geom as G  # noqa: E402
sys.path.insert(0, str(G.DIR))
import art  # noqa: E402
from gen_ui import (Obj, obj, entry, component_definition as comp, action, knob_filmstrip_data, overlay_component,  # noqa: E402
                    knob_overlay_data, menu_overlay_data, dump_json, hit_button, HIT_IMAGE)
from knob_indent_line import indent_line_strip  # noqa: E402

T, L = G.L.THEME, G.L
P = json.loads((G.DIR / "params.json").read_text(encoding="utf8"))["params"]
ID = art.index(P)
OUT, PRE = G.DIR / "skins", G.DIR / "preview"
for p in (OUT, PRE):
    p.mkdir(exist_ok=True)
    for old in p.glob("*.*"):
        old.unlink()
BOX, FRAMES = 72, 101
ST = (1 - G.CT * G.CT) ** 0.5


def font(size, kind="bold"):
    return ImageFont.truetype(str(HERE / "fonts" / ("TitilliumWeb-%s.ttf" % kind.capitalize())), int(round(size)))


def handle(i): return "Parameter %d" % i
def rect(*v): return " ".join(str(int(round(x))) for x in v)
def argb(c): return "ff%02x%02x%02x" % tuple(c[:3])


SHOW = {ID[k]: v for k, v in art.SHOW.items()}
def norm(i): return SHOW.get(i, float(P[i]["default"]))


class Kit:
    """what art.live() may use: bg, asset, picture, drag, font"""
    font = staticmethod(font)

    def __init__(self):
        self.assets, self.tabs, self.links, self.touch = {}, [], [], []
        dark = argb((22, 19, 16))
        self.defs = {"knob overlay": overlay_component("KnobOverlay", knob_overlay_data(False), dark),
                     "bipolar overlay": overlay_component("KnobOverlay", knob_overlay_data(True), dark),
                     "menu overlay": overlay_component("MenuOverlay", menu_overlay_data(), dark)}

    def asset(self, name, make):
        if name not in self.assets:
            self.assets[name] = make()
        return name

    def frame(self, file, n, v):
        im = self.assets[file]
        h, f = im.height // n, min(n - 1, max(0, int(round(v * (n - 1)))))
        return im.crop((0, f * h, im.width, (f + 1) * h))

    def picture(self, name, file, n, pid, x, y):
        im, i = self.assets[file], ID[pid]
        self.kids.append(entry(name, "Image", Obj([("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", file), ("numFrames", n), ("handleName", "Data")]),
                               rect(x, y, im.width, im.height // n), "No", "Show", "Always", remap=[("Data", handle(i))]))
        self.fg.alpha_composite(self.frame(file, n, norm(i)), (int(x), int(y)))

    def acts(self, over):
        return [action("Mouse Down", "Q-Link", "Data", ""), action("Double Click", "Show Overlay", "Data", over), action("Enter Pressed", "Show Overlay", "Data", over)]

    def drag(self, pid, x, y, w, h):
        self.asset("none.png", lambda: Image.new("RGBA", (8, 16)))
        self.defs["drag"] = comp(self.acts("bipolar overlay"), [entry("knob", "Knob", knob_filmstrip_data("none.png", 2, "Horizontal"), rect(0, 0, w, h), "No", "Show", "Always")], "00000000")
        self.place(P[ID[pid]]["name"] + " drag", "drag", ID[pid], x, y, w, h)

    def place(self, name, key, i, x, y, w, h):
        self.kids.append(entry(name, key, obj(("version", 1), ("handleName", "Data")), rect(x, y, w, h), "Yes", "Hide", "Always", remap=[("Data", handle(i))]))
        self.touch.append((self.page.id, name, x, y, w, h, i))

    def text(self, pid, x, y, w, h, size, colour, just="left", sample=None):
        """live text that takes no touch"""
        i = ID[pid]
        key = "text %d %d %d %s %s" % (size, w, h, argb(colour), just)
        if key not in self.defs:
            label = obj(("version", 1), ("textStyle", obj(("version", 1), ("font", obj(("version", 1), ("name", "Titillium Web"), ("style", "SemiBold"), ("height", float(size)))),
                        ("colour", argb(colour)), ("justification", just + " verticallyCentred"), ("case", "Original"))), ("type", "Value"), ("handleName", "Data"))
            self.defs[key] = comp([], [entry("value", "Label", label, rect(0, 0, w, h), "No", "Show", "Always")], "00000000", ignore_mouse=True)
        self.kids.append(entry(pid + " text", key, obj(("version", 1), ("handleName", "Data")), rect(x, y, w, h), "No", "Show", "Always", remap=[("Data", handle(i))]))
        s = P[i]["display"] if sample is None else sample
        ImageDraw.Draw(self.fg).text((x + (w if just == "right" else 0), y + h / 2), s, font=font(size * .72), fill=tuple(colour), anchor="rm" if just == "right" else "lm")

    def hit(self, pid, x, y, w, h):
        """an unseen key over a drawn or live line"""
        self.asset(HIT_IMAGE, lambda: Image.new("RGBA", (8, 8)))
        self.kids.append(hit_button("tap " + pid, 1, 1, rect(x, y, w, h), remap=[("Data", handle(ID[pid]))]))
        self.touch.append((self.page.id, pid, x, y, w, h, ID[pid]))

    def cell(self, c):
        i = ID[c.pid]
        x0, y0, x1, y1 = c.box
        w, h = x1 - x0, y1 - y0
        over = "menu overlay" if c.pid in L.MENU else "bipolar overlay" if c.pid in L.BIPOLAR else "knob overlay"
        col = T["warm"]
        wx0, wy0, wx1, wy1 = c.window
        kx, ky = c.knob
        tw = wx1 - wx0 - 12
        tag = "s" if c.compact else "b"
        children = [entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "10ffffff"), ("outlineColour", argb(T["focus"])), ("backgroundInset", 1.0), ("outlineThickness", 2.0)),
                          rect(0, 0, w, h), "No", "Show", "WhenFocussed")]
        if not c.switch:
            dy = -c.tall * 1.008 * ST * G.PPU
            file = self.asset("pointer_%s.png" % tag, lambda: indent_line_strip(
                BOX, FRAMES, (BOX / 2, BOX / 2 + dy), (c.radius * G.CAP * G.PPU, 0), (0, -c.radius * G.CAP * G.CT * G.PPU),
                sweep=G.SWEEP, rho=(.10, 1.20), width=.24, depth=1.0, paint=T["pointer"]))
            children.append(entry("knob", "Knob", knob_filmstrip_data(file, FRAMES), rect(kx - x0 - BOX / 2, ky - y0 - BOX / 2, BOX, BOX), "No", "Show", "Always"))
        key = "cell %s %d %d %d %s %d" % (tag, w, tw, c.size, over, c.switch)
        if key not in self.defs:
            label = obj(("version", 1), ("textStyle", obj(("version", 1), ("font", obj(("version", 1), ("name", "Titillium Web"), ("style", "SemiBold"), ("height", float(c.size)))),
                        ("colour", argb(col)), ("justification", "left verticallyCentred"), ("case", "Original"))), ("type", "Value"), ("handleName", "Data"))
            children.append(entry("value", "Label", label, rect(wx0 - x0 + 9, wy0 - y0, tw, wy1 - wy0), "No", "Show", "Always"))
            self.defs[key] = comp(self.acts(over), children, "00000000", ignore_mouse=c.switch)
        if c.switch:            # its square key takes the taps; this is only the read-out
            self.kids.append(entry(P[i]["name"] + " value", key, obj(("version", 1), ("handleName", "Data")), rect(x0, y0, w, h), "No", "Show", "Always",
                                   remap=[("Data", handle(i))]))
        else:
            self.place(P[i]["name"], key, i, x0, y0, w, h)
            self.fg.alpha_composite(self.frame(file, FRAMES, norm(i)), (int(kx - BOX / 2), int(ky - BOX / 2)))
        f = font(c.size * .72)
        widest = max([P[i]["display"]] + P[i]["choices"], key=f.getlength)
        if f.getlength(widest) > tw:
            print("  tight read-out: %s %s '%s' %d > %d" % (self.page.id, c.pid, widest, f.getlength(widest), tw))
        ImageDraw.Draw(self.fg).text((wx0 + 9, (wy0 + wy1) / 2), P[i]["display"] or "-", font=f, fill=col, anchor="lm")

    def mini(self, m):
        """page 1's small knobs: the body is in the plate, the pointer turns over it"""
        i = ID[m["pid"]]
        x, y = m["at"]
        radius, tall = G.MINI
        dy = -tall * 1.008 * ST * G.PPU
        file = self.asset("pointer_m.png", lambda: indent_line_strip(
            56, FRAMES, (28, 28 + dy), (radius * G.CAP * G.PPU, 0), (0, -radius * G.CAP * G.CT * G.PPU),
            sweep=G.SWEEP, rho=(.10, 1.20), width=.28, depth=1.0, paint=T["pointer"]))
        over = "menu overlay" if m["pid"] in L.MENU else "bipolar overlay" if m["pid"] in L.BIPOLAR else "knob overlay"
        key = "mini %s" % over
        if key not in self.defs:
            self.defs[key] = comp(self.acts(over), [
                entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "10ffffff"), ("outlineColour", argb(T["focus"])), ("backgroundInset", 1.0), ("outlineThickness", 2.0)),
                      rect(0, 0, 56, 56), "No", "Show", "WhenFocussed"),
                entry("knob", "Knob", knob_filmstrip_data(file, FRAMES), rect(0, 0, 56, 56), "No", "Show", "Always")], "00000000")
        self.place(P[i]["name"], key, i, x - 28, y - 28, 56, 56)
        self.fg.alpha_composite(self.frame(file, FRAMES, norm(i)), (x - 28, y - 28))

    def square_key(self, name, k):
        """the lit / pressed key is cut from the second plate; at rest the plate itself shows"""
        i = ID[k["pid"]]
        x0, y0, x1, y1 = k["box"]
        w, h = x1 - x0, y1 - y0
        slug = "%s_%s" % (self.page.id.lower().replace(" ", ""), name.lower().replace(" ", ""))
        on = self.asset("lit_%s.png" % slug, lambda: self.lit.crop(k["box"]))
        off = self.asset("rest_%s.png" % slug, lambda: self.plate.crop(k["box"]))

        def button(label, a, b, bid, group, rng=None):
            data = obj(("version", 2), ("onImage", a), ("offImage", b), ("buttonId", bid), ("numButtonsInGroup", group), ("handleName", "Data"), ("gestureBehaviour", "Instant"))
            key = "key " + label
            self.defs[key] = comp([], [entry("button", "Button", data, rect(0, 0, w, h), "No", "Show", "Always")], "00000000")
            self.kids.append(entry(P[i]["name"] + " " + label, key, obj(("version", 1), ("handleName", "Data")), rect(x0, y0, w, h), "No",
                                   "Hide" if rng else "Show", "Always", remap=[("Data", handle(i))],
                                   invalidating=["RangedEnabling/%d/%d/%d/%s" % (rng + (handle(i),))] if rng else None))

        nth, of = k.get("of", (1, 1))
        button(slug, on, off, nth, of)
        lit_now = (norm(i) >= .5) if of == 1 else round(norm(i) * (of - 1)) == nth
        self.touch.append((self.page.id, name, x0, y0, w, h, i))
        if lit_now:
            self.fg.alpha_composite(self.assets[on], (x0, y0))

    def gated(self, name, file, make, x, y, value, count, pid):
        """a picture shown only while the choice `pid` is at `value` of `count`; it takes the taps under it"""
        self.asset(file, make)
        im = self.assets[file]
        i = ID[pid]
        key = "gated " + file
        self.defs[key] = comp([], [entry("picture", "Image", obj(("version", 2), ("imageType", "Regular"), ("colour", "0"), ("image", file), ("handleName", "Data")),
                                          rect(0, 0, im.width, im.height), "No", "Show", "Always", remap=[("Data", "Data")])], "00000000", ignore_mouse=True)
        self.kids.append(entry(name, key, obj(("version", 1), ("handleName", "Data")), rect(x, y, im.width, im.height), "No", "Hide", "Always",
                               remap=[("Data", handle(i))], invalidating=["IndexedEnabling/%d/%d/%s" % (value, count, handle(i))]))
        if round(norm(i) * (count - 1)) == value:
            self.fg.alpha_composite(im, (int(x), int(y)))

    def build(self, page):
        self.page, self.kids = page, []
        slug = page.id.lower().replace(" ", "")
        self.plate = Image.open(G.CHASSIS / ("plate_%s.png" % slug)).convert("RGBA")
        self.lit = Image.open(G.CHASSIS / ("plate_%s_lit.png" % slug)).convert("RGBA") if page.keys else None
        self.bg, self.fg = self.plate.copy(), Image.new("RGBA", self.plate.size)
        art.live(page, self)
        for m in page.minis:
            self.mini(m)
        for c in page.cells:
            self.cell(c)
        for name, k in page.keys.items():
            self.square_key(name, k)
        art.gates(page, self)
        groups, boxes = [], []
        for _, _, (x0, x1), col in page.columns:
            groups.append([ID[c.pid] for c in col])
            top, end = col[0].box[1] - 1, col[-1].box[3] + 1
            boxes.append(rect(x0 + 3, top, x1 - x0 - 6, end - top))
        n = len(self.tabs)
        file = "page_%d.png" % n
        self.assets[file] = self.bg.convert("RGB")
        fn, sub = page.d["key"], page.d["tab"]
        self.tabs.append(obj(("version", 1), ("tabName", page.id), ("fnKeyIndex", fn), ("fnKeySubIndex", sub),
                             ("componentDefinition", comp([], self.kids, T["back"], bg_image=file)), ("qlinkBoundsData", boxes)))
        self.links.append(obj(("Tab", fn + 1), ("SubTab", sub + 1), ("Bank Direction", "Column"), ("Q-Links", qmap(groups))))
        im = self.bg.copy()
        im.alpha_composite(self.fg)
        im.convert("RGB").save(PRE / ("%d-%s.png" % (n + 1, page.id)))
        d = ImageDraw.Draw(im)
        for b in boxes:
            x, y, w, h = map(int, b.split())
            d.rounded_rectangle((x, y, x + w, y + h), 6, outline=(70, 255, 130), width=3)
        im.convert("RGB").save(PRE / ("%d-%s (Q-Link frames).png" % (n + 1, page.id)))


def qmap(groups):
    q = {13 + c - 4 * r: v for c, col in enumerate(groups) for r, v in enumerate(col)}
    return Obj(("Q-Link %d" % n, q.get(n, -1)) for n in range(1, 17))


K = Kit()
for page in G.PAGES:
    K.build(page)
for a, (pa, na, ax, ay, aw, ah, _) in enumerate(K.touch):
    assert aw >= 48 and ah >= 48 and ax >= 0 and ay >= 0 and ax + aw <= G.W and ay + ah <= G.H, (pa, na, aw, ah)
    for pb, nb, bx, by, bw, bh, _ in K.touch[a + 1:]:
        assert not (pa == pb and ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah), ("touch areas overlap", pa, na, nb)
placed = {t[6] for t in K.touch}
missing = [pid for pid, i in ID.items() if i not in placed and not art.SKIP(pid)]
assert not missing, "on no page: %s" % missing
for name, im in K.assets.items():
    im.save(OUT / name, optimize=True)
mb = sum(im.width * im.height * 4 for im in K.assets.values()) / 1e6
strings = [obj(("key", handle(p["index"])), ("value", p["choices"])) for p in P if p["kind"] == "choice" and p["choices"] and p["index"] in placed]
info = obj(("version", 1), ("type", "CompleteDescription"))
tui = obj(("version", 1), ("componentDefinitions", obj(("version", 2), ("importFiles", []), ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in K.defs.items()]))),
          ("replacementStrings", strings), ("info", info), ("tabs", K.tabs))
q = obj(("version", 4), ("info", info), ("Screen Mode Q-Links", obj(("version", 4), ("map", K.links))), ("Program Mode Q-Links", qmap([[ID[k] for k in c] for c in art.PROGRAM_MODE])))
for fn, data in (("TUI", obj(("pageData", tui))), ("Q-Links", q)):
    (OUT / (fn + ".json")).write_text(dump_json(data) + "\n", encoding="utf8")
print("skin: %s, %d pages, %d images, %.0f MB unpacked, all %d controls placed" % (G.NAME, len(K.tabs), len(K.assets), mb, len(placed)))
