"""Jumpz: programs -> engine probe -> native build (parameter list) -> skin -> logo check -> tile ->
native + arm32 + arm64 -> host_sim -> preset report -> previews -> CPU timing.   python tools/build_all.py [--wav]
The panel plates are baked art (python tools/make_skin.py --render); this never runs Blender."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sdk = Path(os.environ.get("MPC_SDK", root.parents[1])).resolve()
hand = Path(os.environ.get("GC_HANDBOOK", sdk / "plugins/GreasyCratez-Handbook"))
py = sys.executable
os.environ["PYTHONUTF8"] = "1"


def run(*args, log=None):
    print(">", *args, flush=True)
    r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = r.stdout.decode(errors="replace")
    print(text, flush=True)
    if log:
        Path("build/" + log).write_text(text, encoding="utf8")
    r.check_returncode()
    return text


ext = ".exe" if os.name == "nt" else ""
dll = "build/native/jumpz." + ("dll" if ext else "so")
sim = sdk / ".sdk-tools" / ("host_sim" + ext)
report = sdk / ".sdk-tools" / ("preset_report_check" + ext)
Path("build").mkdir(exist_ok=True)
builder = str(sdk / "tools/build.py")
run(py, "tools/bank.py")
run(py, "tools/probe.py", "--no-speed", *(["--wav"] if "--wav" in sys.argv else []), log="probe.log")
shutil.rmtree("skins", ignore_errors=True)
run(py, builder, str(root), "--target", "native", log="native.log")
run(py, "tools/make_skin.py", log="skin.log")
run(py, str(hand / "tools/logo_check.py"), str(root), log="logo.log")
run(py, str(sdk / "tools/make_tile.py"), str(root), "--background", "build/tile_art.png", "--dim", "0.05", "--blur", "0",
    "--accent", "ff3a6cc4", "--preview", "build/grid.png")
run(py, builder, str(root), log="sdk.log")
run(str(sim), dll, "test", "--wav", "build/test.wav", log="host.log")
run(str(report), dll, log="preset.log")
run(py, str(sdk / "tools/preview_ui.py"), str(root), log="preview.log")
# CPU is timed last
run(str(root / "build" / ("probe" + ext)), "speed", log="speed.log")
print("Jumpz standalone build and tests complete")
