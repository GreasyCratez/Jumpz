"""Jumpz's own pieces: the textured black ground, the outline name (our own word, drawn hollow), the voice lamps."""
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import numpy as np

import geom as G

L = G.L
S = 3


def index(params):
    return {p["name"]: p["index"] for p in params}


def ground(s, n):
    w, h = G.W, G.H
    rng = np.random.default_rng(80 + n)
    a = np.array(L.MATERIALS["panel"], float) + rng.normal(0, 2.6, (h * 2, w * 2))[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((w * s, h * s), Image.BICUBIC).convert("RGBA")


def outline_name(im, x, y, height, word="JUMPZ"):
    """hollow letters: a heavy face, its edge kept and its inside cut away"""
    path = str(G.ROOT / "kit" / "fonts" / "TitilliumWeb-Black.ttf")
    f = ImageFont.truetype(path, int(height * 0.98))
    w = int(f.getlength(word)) + 40
    m = Image.new("L", (w, int(height * 1.3)))
    ImageDraw.Draw(m).text((12, m.height // 2), word, font=f, fill=255, anchor="lm")
    edge = max(3, int(height * 0.045)) | 1
    ring = ImageChops.subtract(m.filter(ImageFilter.MaxFilter(edge)), m.filter(ImageFilter.MinFilter(edge)))
    wide = ring.resize((int(ring.width * 1.35), ring.height), Image.LANCZOS)
    ink = Image.new("RGBA", wide.size, L.THEME["name"] + (255,))
    ink.putalpha(wide)
    im.alpha_composite(ink, (int(x), int(y + (height - ink.height) / 2)))


def lamp_strip(w, h, step):
    """16 frames: which of four voice lamps burn"""
    im = Image.new("RGBA", (w, h * 16))
    for n in range(16):
        q = Image.new("RGBA", (w * S, h * S))
        d = ImageDraw.Draw(q)
        for i in range(4):
            cy = (9 + step * i) * S
            cx = w * S / 2
            if n >> i & 1:
                glow = Image.new("RGBA", q.size)
                ImageDraw.Draw(glow).ellipse((cx - 8 * S, cy - 8 * S, cx + 8 * S, cy + 8 * S), fill=(255, 50, 30, 170))
                q.alpha_composite(glow.filter(ImageFilter.GaussianBlur(2.5 * S)))
                d = ImageDraw.Draw(q)
            d.ellipse((cx - 4.5 * S, cy - 4.5 * S, cx + 4.5 * S, cy + 4.5 * S), fill=(255, 96, 70, 255) if n >> i & 1 else (78, 14, 12, 255))
        im.paste(q.resize((w, h), Image.LANCZOS), (0, n * h))
    return im


SHOW = {}


def live(page, K):
    if not page.compact:
        if page.id == "VOICES":
            for i in range(7):
                K.text("Chord %d" % (i + 2), 1036, 102 + 38 * i, 130, 36, 28, L.THEME["warm"])
        return
    x, y = L.LAMPS
    for n, pid in enumerate(("Lamps 1-4", "Lamps 5-8")):
        K.picture("lamps %d" % n, K.asset("lamps.png", lambda: lamp_strip(16, 96, 26)), 16, pid, x - 8, y - 9 + 104 * n)


def gates(page, K):
    pass


PROGRAM_MODE = [["Osc 2 Freq", "Pulse Width", "Osc 2 Detune", "Portamento"], ["Cutoff", "Resonance", "Modulation", "F Decay"],
                ["F Attack", "F Sustain", "Attack", "Release"], ["LFO Rate", "Freq Depth", "Unison", "Volume"]]
SKIP = lambda pid: pid.startswith("Lamps") or (pid.startswith("Chord ") and pid[6:].isdigit())   # noqa: E731
