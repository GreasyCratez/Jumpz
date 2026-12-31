"""Jumpz skin.   python tools/make_skin.py            the live skin over the finished plates (seconds)
                    python tools/make_skin.py --render   print and 3D plates first (Blender, minutes)
panel/Jumpz/layout.py = pages, columns, page 1's panel; panel/Jumpz/art.py = name, lamps; panel/kit = print, bake, skin
(the kit of our own Summerz). Writes skins/, docs/skin-preview/ and build/tile_art.png."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

import gc_mark

here = Path(__file__).resolve().parent
root, panel = here.parent, here / "panel"
mine = panel / "Jumpz"
# the previews show one program's values
data = json.loads((root / "build/params.json").read_text(encoding="utf8"))
SHOWN = {"Lamps 1-4": (5 / 15, ""), "Lamps 5-8": (2 / 15, "")}
for p in data["params"]:
    if p["name"] in SHOWN:
        p["default"], p["display"] = SHOWN[p["name"]]
(mine / "params.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
env = dict(os.environ, STUDY="Jumpz", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", MPC_SDK=os.environ.get("MPC_SDK", str(root.parents[1])))
if "--render" in sys.argv:
    blender = os.environ.get("BLENDER", r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe")
    draft = ["--draft"] if "--draft" in sys.argv else []
    subprocess.run([sys.executable, "kit/paint.py"], cwd=panel, env=env, check=True)
    subprocess.run([blender, "-b", "--python-exit-code", "1", "-P", "kit/bake.py", "--", "--all"] + draft, cwd=panel, env=env, check=True)
subprocess.run([sys.executable, "kit/skin.py"], cwd=panel, env=env, check=True)
for made, to in (("skins", root / "skins"), ("preview", root / "docs/skin-preview")):
    shutil.rmtree(to, ignore_errors=True)
    shutil.copytree(mine / made, to)
    shutil.rmtree(mine / made)
# tile art (3 x the tile): a piece of the panel, the name's place left dark
page = Image.open(root / "docs/skin-preview/1-JUMPZ.png").convert("RGB")
(root / "build").mkdir(exist_ok=True)
art = Image.new("RGBA", (810, 330), (15, 15, 17, 255))
art.paste(page.crop((480, 60, 1000, 270)).resize((810, 327), Image.LANCZOS), (0, 0))
for y in range(236, 330, 9):
    art.paste((52, 96, 176, 255), (0, y, 810, y + 2))
gc_mark.stamp(art, 18, 14, 120, (238, 240, 244))
art.convert("RGB").save(root / "build/tile_art.png")
