"""geom.py - where everything sits (1280 x 628), worked out from <Plugin>/layout.py.
Painter, Blender bake and skin all read this file. No packages needed, so Blender's Python can import it."""
import importlib.util
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = os.environ["STUDY"]
DIR = ROOT / NAME
_s = importlib.util.spec_from_file_location("layout", DIR / "layout.py")
L = importlib.util.module_from_spec(_s)
_s.loader.exec_module(L)

W, H, PPU, TILT, PANEL_Z, CHEEK = 1280, 628, 100.0, 15.0, 0.42, 36
MINI = (0.21, 0.24)          # page 1's own knobs
CT = math.cos(math.radians(TILT))
CAP, SWEEP = 0.56, 270.0
KNOB, SMALL = (0.33, 0.37), (0.25, 0.30)      # radius, height: full pages, page 1's compact columns
HEADER_Y = 40
CHASSIS = DIR / "chassis"
# full pages: band, cells, thin band
BAND, FOOT = (64, 94), (616, 624)
ROW0, PITCH, CELL_H, WIN_H = 98, 129, 124, 42
# page 1's compact columns
C_HEAD, C_ROW0, C_PITCH, C_CELL = (318, 344), 347, 68, 66
C_EDGES = (36, 338, 640, 942, 1244)


class Cell:
    def __init__(self, pid, label, box, colour, size, compact, switch):
        self.pid, self.label, self.box, self.colour, self.size = pid, label, box, colour, size
        self.compact, self.switch = compact, switch
        x0, y0, x1, y1 = box
        if compact:
            self.radius, self.tall = SMALL
            self.knob = (x0 + 34, y0 + 33)
            self.name = (x0 + 72, y0 + 14)
            self.window = (x0 + 70, y0 + 29, min(x1 - 6, x0 + 228), y0 + 63)
        else:
            self.radius, self.tall = KNOB
            self.knob = (x0 + 50, y0 + 66)
            self.name = (x0 + 103, y0 + 36)
            self.window = (x0 + 100, y0 + 56, x1 - 9, y0 + 56 + WIN_H)


class Page:
    """columns: [(title, colour, (x0, x1) of its band, [Cell])]; every column is one Q-Link group.
    keys: page 1's and the switches' square keys, each dict(box touch rect, cap rect, lamp point, colour, pid)."""
    def __init__(self, d):
        self.d, self.id = d, d["id"]
        self.compact = d.get("compact", False)
        self.columns, self.cells, self.keys, self.minis = [], [], {}, []
        self.frames, self.notes = d.get("frames", []), d.get("notes", [])
        n = len(d["cols"])
        for c, (title, colour, items) in enumerate(d["cols"]):
            if self.compact:
                seg = (C_EDGES[c], C_EDGES[c + 1])
                fx, w = seg[0] + 5, seg[1] - seg[0] - 10
            else:
                fx, w = 44 + 300 * c, 292
                seg = (36 if c == 0 else fx - 4, 1244 if c == 3 else fx + w + 4)
                fx, w = fx + 5, w - 10
            col = []
            for r, it in enumerate(items):
                pid, label = it[0], it[1]
                o = it[2] if len(it) > 2 else {}
                y = C_ROW0 + C_PITCH * r if self.compact else ROW0 + PITCH * r
                switch = pid in L.SWITCH
                cell = Cell(pid, label, (fx, y, fx + w, y + (C_CELL if self.compact else CELL_H)), colour,
                            o.get("size", 28), self.compact, switch)
                if switch:
                    kx, ky = cell.knob
                    if self.compact:
                        self.keys[pid] = dict(pid=pid, box=(kx - 28, y + 6, kx + 28, y + 62), cap=(kx - 22, y + 14, kx + 22, y + 56),
                                              lamp=(kx, y + 24), rgb=L.SWITCH[pid], of=(1, 1))
                    else:
                        self.keys[pid] = dict(pid=pid, box=(kx - 28, y + 36, kx + 28, y + 96), cap=(kx - 22, y + 44, kx + 22, y + 90),
                                              lamp=(kx, y + 55), rgb=L.SWITCH[pid], of=(1, 1))
                self.cells.append(cell)
                col.append(cell)
            self.columns.append((title, colour, seg, col))
        if self.compact:
            for pid, label, col, row in L.KNOBS:
                k = (L.cx(col), L.KNOB_A if row == "A" else L.KNOB_B)
                self.minis.append(dict(pid=pid, label=label, at=k, cap=L.CAP_A if row == "A" else L.CAP_B))
            def add(name, pid, label, x, top, of, cap_y):
                self.keys[name] = dict(pid=pid, name=label, of=of or (1, 1), box=(x - 26, top, x + 26, top + 50),
                                       cap=(x - 21, top + 14, x + 21, top + 46), lamp=(x, top + 23), rgb=L.KEYCOL, cap_y=cap_y)
            for i, (pid, label, col, row, of) in enumerate(L.KEYS):
                top = L.ROW_A if row == "a" else L.ROW_B
                add("K%d" % i, pid, label, L.cx(col), top, of, top - 5)
            for i, (pid, label, x, of) in enumerate(L.HEAD_KEYS):
                add("H%d" % i, pid, label, x, 8, of, 8)


PAGES = [Page(d) for d in L.PAGES]
