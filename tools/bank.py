"""The 64 programs -> src/jz_programs.h.   python tools/bank.py [--level]
--level reads build/levels.txt (from the probe) and trims each program's Volume towards one loudness."""
import json
import math
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
src = (root / "src/jz_params.h").read_text(encoding="utf8")
DEFS = []
for line in src[src.index("kDefs[kNumParams]"):].splitlines():
    m = re.match(r'\s*\{ "(\w+)",\s*"([^"]*)",\s*K::(\w+),\s*([^,]+),\s*([^,]+),\s*([^,]+),', line)
    if m:
        DEFS.append((m.group(1), float(m.group(4).rstrip("f")), float(m.group(5).rstrip("f")), float(m.group(6).rstrip("f"))))
NSOUND = next(i for i, d in enumerate(DEFS) if d[0] == "pic_a")
IDS = [d[0] for d in DEFS]


def p(**kw):
    return kw


def env(f=None, a=None):
    d = {}
    if f:
        d.update(f_att=f[0], f_dec=f[1], f_sus=f[2], f_rel=f[3])
    if a:
        d.update(a_att=a[0], a_dec=a[1], a_sus=a[2], a_rel=a[3])
    return d


# shared starting points
BRASS = p(saw1=1, saw2=1, mix1=1, mix_full=1, pole4=0, detune=11, cutoff=3.6, reso=2.2, env_mod=5.6, **env((1.7, 5.4, 4.6, 3.6), (0.8, 5, 8.6, 3.2)))
STRING = p(detune=14, cutoff=5.6, reso=1.0, env_mod=1.5, chorus=1, spread=45, drift=40, **env((4.5, 6, 7, 5.5), (4.8, 6, 9, 5.6)))
BASS = p(freq1=1, freq2=0, detune=5, cutoff=2.6, reso=2.6, env_mod=5, pole4=1, spread=0, **env((0, 4.2, 1.5, 2), (0, 5, 7, 1.6)))
LEAD = p(unison=1, uni_det=32, porta=3.2, cutoff=5.6, reso=2.5, env_mod=3, detune=8, velocity=0, **env((0.5, 5, 6, 3), (0.3, 5, 9, 2.4)))
PAD = p(detune=12, cutoff=4.4, reso=1.6, env_mod=3, pole4=1, chorus=1, rev_mix=22, spread=55, **env((5.5, 7, 5, 6), (5.4, 6, 9, 6.4)))
KEYS = p(cutoff=4.6, reso=1.6, env_mod=4, velocity=45, **env((0, 5.6, 2, 3), (0, 6.4, 3, 3)))
SYNC = p(sync=1, fenv=1, saw1=1, saw2=1, mix1=0, mix_full=1, freq2=19, cutoff=6.4, reso=1.5, env_mod=2)


def make(base, **kw):
    d = dict(base)
    d.update(kw)
    return d


BANK = [
    # brass (the big stab first)
    ("Kick Door Brass", make(BRASS, unison=0, detune=14, drift=40, spread=35)),
    ("Stadium Stab", make(BRASS, detune=18, cutoff=3.9, env_mod=6, **env((0.6, 5, 3.5, 3.4), (0.2, 5.4, 7.5, 3)))),
    ("Unison Fanfare", make(BRASS, unison=1, uni_det=55, spread=60, cutoff=3.8)),
    ("Soft Horns", make(BRASS, detune=6, cutoff=3.2, reso=1.4, env_mod=4.4, **env((3.3, 5.6, 5, 4), (2.6, 5, 8.6, 3.8)))),
    ("Octave Brass", make(BRASS, freq2=24, detune=9, cutoff=3.5)),
    ("Fat Fifth Stab", make(BRASS, freq2=19, detune=4, cutoff=3.4, env_mod=6.2)),
    ("Synth Horn 4P", make(BRASS, pole4=1, cutoff=3.4, reso=2.8, env_mod=6)),
    ("Pulse Brass", make(BRASS, saw1=0, pulse1=1, pulse2=1, saw2=0, pw=38, cutoff=3.8)),
    ("Swell Brass", make(BRASS, **env((5.2, 6, 6, 4.5), (3.8, 5, 9, 4.2)))),
    ("Arena Opener", make(BRASS, unison=0, detune=20, drift=55, rev_mix=24, chorus=1, velocity=20)),
    # strings and pads
    ("Silk Ensemble", make(STRING)),
    ("Wide Octave Strings", make(STRING, freq2=24, detune=10)),
    ("Cold Cathedral", make(STRING, rev_mix=45, rev_size=80, cutoff=5.0, **env(None, (6, 6, 9, 7)))),
    ("PWM Strings", make(STRING, saw1=0, saw2=0, pulse1=1, pulse2=1, pw=50, pw_depth=5.5, lfo_rate=4.2, lfo_wave=0)),
    ("Slow Horizon", make(PAD, **env((7.2, 7.5, 4, 7), (6.4, 6, 9, 7.2)))),
    ("Glass Ceiling", make(PAD, cutoff=6, reso=3.6, freq2=24, env_mod=1.5)),
    ("Amber Pad", make(PAD, cutoff=3.6, env_mod=2.4)),
    ("Sweeping Tide", make(PAD, reso=5.2, cutoff=2.8, env_mod=5.5, **env((7.6, 8, 2, 6), (3, 6, 9, 6.2)))),
    ("Hollow Choir Pad", make(PAD, saw1=0, saw2=0, pulse1=0, pulse2=1, pw=28, cutoff=5.2, fm_depth=1.2, lfo_rate=6)),
    ("Triangle Mist", make(PAD, saw1=0, saw2=0, freq2=24, cutoff=7, env_mod=0, rev_mix=38)),
    ("Night Drive Pad", make(PAD, pole4=0, cutoff=4.8, chorus=2, echo_mix=18)),
    # basses
    ("Thunder Bass", make(BASS, unison=1, uni_det=25)),
    ("Rubber Pluck Bass", make(BASS, env_mod=6.2, cutoff=1.8, reso=3.8, **env((0, 3.4, 0, 2), (0, 5, 5, 1.6)))),
    ("Sub Floor", make(BASS, saw1=0, saw2=0, mix_full=0, mix_half=1, cutoff=4, env_mod=1)),
    ("Square Low", make(BASS, saw1=0, saw2=0, pulse1=1, pulse2=1, pw=50, cutoff=2.8)),
    ("Growl Bass", make(BASS, reso=4.8, xmod=2.2, freq2=0, cutoff=2.9, env_mod=6, porta=1.6, unison=1, uni_det=12)),
    ("Slide Bass", make(BASS, porta=4.2, unison=1, uni_det=18, env_mod=4.6)),
    ("Two Pole Punch", make(BASS, pole4=0, cutoff=2.2, env_mod=6, **env((0, 4, 1, 2), (0, 4.6, 6, 1.4)))),
    ("Octave Bass", make(BASS, freq2=12, detune=3, cutoff=3)),
    ("Sync Bass", make(SYNC, freq1=1, freq2=7, cutoff=3.4, fenv_amt=3.5, unison=1, uni_det=15, **env((0, 4.6, 1, 2), (0, 5, 7, 1.6)))),
    # leads
    ("Fat Unison Lead", make(LEAD)),
    ("Sync Sweep Lead", make(SYNC, unison=1, uni_det=20, fenv_amt=6.5, porta=2, echo_mix=18, **env((3.2, 6.2, 2.5, 4), (0.2, 5, 9, 3)))),
    ("Sync Scream", make(SYNC, fenv_amt=8.5, reso=3.5, unison=1, uni_det=30, **env((0, 6.6, 1, 4), (0, 5, 9, 2.6)))),
    ("Soft Flute Lead", make(LEAD, saw1=0, saw2=0, freq2=24, unison=0, cutoff=5, fm_depth=1.5, lfo_rate=6.6, porta=2)),
    ("Portamento Siren", make(LEAD, porta=6.5, fm_depth=2.4, lfo_rate=4.5)),
    ("Pulse Lead", make(LEAD, saw1=0, saw2=0, pulse1=1, pulse2=1, pw=32, pw_depth=3)),
    ("Heavy Octaves", make(LEAD, freq2=24, uni_det=45, spread=60, cutoff=5)),
    ("Whistle Lead", make(LEAD, pole4=1, reso=9.6, cutoff=5.2, env_mod=0, mix1=0, mix_full=0, unison=0, porta=2.6, echo_mix=20)),
    ("Ring Road Lead", make(LEAD, xmod=4.5, freq2=19, cutoff=6)),
    # keys and plucks
    ("Electric Keys", make(KEYS, saw1=0, pulse1=1, saw2=0, pw=30, freq2=24)),
    ("Clav Snap", make(KEYS, saw1=0, saw2=0, pulse1=1, pulse2=1, pw=12, cutoff=5.4, **env((0, 4, 0, 2), (0, 5.2, 0, 2)))),
    ("Poly Pluck", make(KEYS, cutoff=2.6, env_mod=6.4, reso=2.8, echo_mix=20, **env((0, 4.2, 0, 4), (0, 5.6, 0, 4.2)))),
    ("Toy Organ", make(KEYS, saw1=0, saw2=0, freq2=31, cutoff=7, env_mod=0, velocity=0, **env(None, (0, 5, 10, 1.5)))),
    ("Full Organ", make(KEYS, saw1=0, saw2=0, pulse1=1, pulse2=1, freq2=24, cutoff=6.2, env_mod=0, velocity=0, chorus=2, **env(None, (0, 5, 10, 1.8)))),
    ("Bell Tower", make(KEYS, saw1=0, saw2=0, freq2=34, xmod=3.2, cutoff=7.2, env_mod=1, rev_mix=30, **env((0, 6, 0, 6), (0, 7.4, 0, 7)))),
    ("Music Box", make(KEYS, saw1=0, saw2=0, freq1=3, freq2=31, cutoff=7, env_mod=0, **env(None, (0, 6, 0, 5.5)))),
    ("Harpsi Saw", make(KEYS, freq2=24, detune=4, cutoff=7, env_mod=1.5, **env(None, (0, 6, 0, 3)))),
    # double and split
    ("Double Brass Strings", make(BRASS, keymode=1, second=11, balance=0)),
    ("Double Octave Stack", make(BRASS, keymode=1, second=5, detune=16, voices=2)),
    ("Split Bass Brass", make(BRASS, keymode=2, split=55, second=22)),
    ("Split Bass Lead", make(LEAD, unison=0, keymode=2, split=55, second=27)),
    ("Split Pluck Pad", make(PAD, keymode=2, split=60, second=43)),
    ("Double Pad Glass", make(PAD, keymode=1, second=16)),
    # chords, effects and odd things
    ("One Finger Minor", make(BRASS, chord=1, chord2=3, chord3=7, chord4=12)),
    ("Ninth Chord Hit", make(BRASS, chord=1, chord2=4, chord3=7, chord4=11, chord5=14, voices=2, **env((0.3, 4.8, 2, 4), (0, 5.4, 4, 4)))),
    ("Stacked Fifths", make(PAD, chord=1, chord2=7, chord3=14, chord4=19)),
    ("Sample Hold Robot", make(KEYS, lfo_wave=3, fm_filt=1, fm_osc1=0, fm_osc2=0, fm_depth=6.5, lfo_rate=7.4, reso=6.5, pole4=1, cutoff=4, **env(None, (0, 5, 9, 3)))),
    ("Random Arcade", make(LEAD, unison=0, lfo_wave=3, fm_depth=6, lfo_rate=7.8, echo_mix=28)),
    ("Ocean Wind", make(PAD, mix1=0, mix_full=0, noise=1, reso=6, cutoff=4.2, env_mod=2, fm_filt=1, fm_depth=4, lfo_rate=2, lfo_wave=0)),
    ("Helicopter", make(PAD, mix1=0, mix_full=0, noise=1, fm_filt=1, fm_depth=7, lfo_wave=2, lfo_rate=8, env_mod=0, **env(None, (2, 5, 10, 5)))),
    ("Rising Alarm", make(SYNC, lfo_wave=2, fm_depth=4.8, lfo_rate=4.6, fenv_amt=6, **env((7, 6, 6, 5), (0.5, 5, 9, 4)))),
    ("Deep Space Drone", make(PAD, hold=0, drift=80, detune=30, porta=6, reso=4, lfo_rate=1.4, pw_depth=6, pulse1=1, pulse2=1, rev_mix=50, rev_size=90, echo_mix=25)),
    ("Low Riser", make(PAD, freq1=1, freq2=0, unison=1, uni_det=45, porta=5, reso=3.5, cutoff=2.2, env_mod=6, **env((8, 7, 5, 6), (4, 6, 9, 6)))),
    ("Plain Start", p()),
]
assert len(BANK) == 64, len(BANK)
assert len({n for n, _ in BANK}) == 64

trim = json.loads((root / "tools/bank_levels.json").read_text()) if (root / "tools/bank_levels.json").exists() else {}
if "--level" in sys.argv:
    want = -20.0
    for line in (root / "build/levels.txt").read_text().split("\n"):
        if not line.strip():
            continue
        name, rms, peak = line.rsplit(None, 2)
        rms, peak = float(rms), float(peak)
        step = min(want - rms, -2.0 - 20 * math.log10(max(peak, 1e-6)))   # gain still wanted, peaks under -2 dB
        trim[name] = max(15, min(100, round(trim.get(name, 70) * 10 ** (step / 40.0))))     # Volume is a square law
    (root / "tools/bank_levels.json").write_text(json.dumps(trim, indent=1) + "\n")

out = ["// Written by tools/bank.py - do not edit.", "#pragma once", '#include "jz_params.h"', "namespace jz {",
       "struct Program { const char* name; float v[kNumSound]; };", "constexpr int kNumPrograms = 64;",
       "inline const Program kPrograms[kNumPrograms] = {"]
for name, d in BANK:
    d = dict(d)
    if name in trim:
        d["volume"] = trim[name]
    unknown = set(d) - set(IDS)
    assert not unknown, (name, unknown)
    vals = []
    for pid, lo, hi, df in DEFS[:NSOUND]:
        v = d.get(pid, df)
        assert lo <= v <= hi, (name, pid, v)
        vals.append("%gf" % v if "." in "%g" % v else "%g" % v)
    out.append('    { "%s", { %s } },' % (name, ", ".join(vals)))
out += ["};", "}  // namespace jz"]
(root / "src/jz_programs.h").write_text("\n".join(out) + "\n", encoding="utf8", newline="\n")
print("programs: 64 written, %d with a level trim" % len(trim))
