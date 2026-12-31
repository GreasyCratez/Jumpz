#!/usr/bin/env python3
"""Turns every Q-Linked parameter of the real library while keys are played (the shared qlink_check plays no notes).
Run after tools/build_all.py:  python tools/qlink_notes.py"""
import json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import build as sdk_build

exe = HERE / "build" / "qlink_notes.exe"
subprocess.run(sdk_build.find_zig(None) + ["c++", "-O2", "-std=c++17", "-I", str(HERE.parents[1] / "framework"),
               str(HERE / "tools" / "qlink_notes.cpp"), "-o", str(exe)], check=True)
ids = re.findall(r'\{ "(\w+)",\s*"[^"]*",\s*K::', (HERE / "src" / "jz_params.h").read_text(encoding="utf8"))
params = json.loads((HERE / "build" / "params.json").read_text(encoding="utf8"))["params"]
used = {v for page in json.loads((HERE / "skins" / "Q-Links.json").read_text(encoding="utf8"))["Screen Mode Q-Links"]["map"]
        for v in page["Q-Links"].values() if v >= 0}


def around(n):
    """What has to be set before this parameter can be heard (values from 0 to 1)."""
    more = {}
    if n == "pw": more = {"pulse1": 1.0, "saw1": 0.0}
    if n in ("lfo_rate", "lfo_wave", "fm_osc1", "fm_osc2"): more = {"fm_depth": 0.6}
    if n == "fm_filt": more = {"fm_depth": 0.8, "cutoff": 0.4}
    if n == "fm_depth": more = {}
    if n in ("pw_depth", "pw_osc1", "pw_osc2"): more = {"pulse1": 1.0, "pulse2": 1.0, "pw_depth": 0.7}
    if n == "fenv_amt": more = {"fenv": 1.0}
    if n in ("detune", "saw2", "pulse2", "freq2", "sync", "fenv", "mix_half"): more = {"mix_full": 1.0, "freq2": 0.4}
    if n == "mix_half": more = {"mix_full": 0.0}
    if n == "sync": more["freq2"] = 0.4
    if n in ("env_mod", "f_att", "f_dec", "f_sus", "f_rel", "track"): more = {"cutoff": 0.3, "env_mod": 0.6, "f_sus": 0.2}
    if n == "f_dec": more = {"cutoff": 0.3, "env_mod": 0.7, "f_sus": 0.0}
    if n == "f_sus": more = {"cutoff": 0.3, "env_mod": 0.7, "f_dec": 0.2}
    if n in ("reso", "pole4"): more = {"cutoff": 0.4}
    if n == "a_dec": more = {"a_sus": 0.0}
    if n == "a_sus": more = {"a_dec": 0.2}
    if n.startswith("lev_"): more = {"lev_dep": 0.8}
    if n == "uni_det": more = {"unison": 1.0}
    if n == "bend2" or n == "bend": more = {}
    if n in ("split", "second", "balance"): more = {"keymode": 1.0 if n != "split" else 1.0}
    if n == "keymode": more = {"second": 0.2}
    if n.startswith("echo_") and n != "echo_mix": more = {"echo_mix": 0.7, "echo_time": 0.0}
    if n == "rev_size": more = {"rev_mix": 0.7}
    more.pop(n, None)
    return more


# moves the sound, but not at every one of the eleven positions of a 2 s test, or needs a bend, lever or new keys
ALLOW = {"bend": "no bend is sent by this test", "bend2": "no bend is sent by this test", "chord": "learns from keys held as it is switched on",
         "hold": "needs a key release", "velocity": "one velocity in this test", "pressure": "no pressure is sent",
         "f_rel": "needs a key release", "a_rel": "needs a key release"}


def job(p):
    n = ids[p["index"]]
    r = subprocess.run([str(exe), str(HERE / "build" / "native" / "jumpz.dll"), str(p["index"])] +
                       ["%d=%.5f" % (ids.index(k), v) for k, v in around(n).items()], capture_output=True, text=True)
    return r.returncode, r.stdout.strip() or "LOOK  %s: no answer (exit %d)" % (n, r.returncode)


todo = [p for p in params if p["index"] in used]
look = 0
with ThreadPoolExecutor(1) as pool:
    for p, (code, text) in zip(todo, pool.map(job, todo)):
        why = ALLOW.get(ids[p["index"]]) if "NOWHERE" not in text else None
        print(text + (" (allowed: %s)" % why if code and why else ""), flush=True)
        look += code != 0 and not why
print("qlink_notes: %d of %d to look at" % (look, len(todo)))
sys.exit(1 if look else 0)
