"""Jumpz panel: the 1980 machine's own: black textured case between dark wood cheeks, fine blue horizontal pinstripes, an
outline name on the black hood, small black knobs, square black keys with red lamps."""
BLUE = (58, 108, 196)
STRIPE = (52, 96, 176)
INK = (238, 240, 244)
THEME = dict(ink=INK, soft=(176, 182, 194), line=(150, 160, 180), warm=(240, 244, 250), read=(240, 244, 250),
             name=(226, 230, 236), focus=(120, 180, 255), pointer=(246, 248, 252), back="ff0c0c0e")
MATERIALS = dict(panel=(15, 15, 17), knob=(14, 14, 16), cap=(58, 68, 88), collar=(96, 108, 130), rim=(10, 10, 12),
                 wood=((40, 20, 10), (82, 44, 22), (128, 76, 40)))
BIPOLAR = {"Master Tune", "Balance", "Osc 2 Detune"}
MENU = {"Lower Sound"}
KEYCOL = (26, 26, 30)
SWITCH = {n: KEYCOL for n in ("Unison", "Saw 1", "Pulse 1", "Saw 2", "Pulse 2", "Sync", "F-Env", "Cross", "4 Pole", "Track",
                              "Filter Osc 1", "Osc 2 Half", "Osc 2 Full", "Noise", "Mod Freq 1", "Mod Freq 2", "Mod Filter",
                              "Mod PW 1", "Mod PW 2", "Hold", "Chord", "Bend Osc 2 Only")}

# ---- page 1's strip: the original's panel, left to right -------------------------------------------------------------
CHEEK = 36
STRIP = (60, 310)                    # the pinstriped control panel
TITLE_Y = 72
COL0, COLW = 66, 69.0
def cx(k): return int(round(COL0 + COLW * (k + 0.5)))
KNOB_A, KNOB_B = 122, 264           # knob centres
CAP_A, CAP_B = 93, 232              # their captions
ROW_A, ROW_B = 172, 242             # key touch rectangles start here (50 high), caption 8 above the cap
SECTIONS = [("MANUAL", 0, 2), ("CONTROL", 2, 3), ("MODULATION", 3, 7), ("OSCILLATORS", 7, 10), ("FILTER", 10, 13), ("FILTER ENVELOPE", 13, 17)]
KNOBS = [("Volume", "VOLUME", 0, "A"), ("Balance", "BALANCE", 1, "A"), ("Master Tune", "TUNE", 0, "B"), ("Drift", "DRIFT", 1, "B"),
         ("Portamento", "PORTA", 2, "A"), ("Osc 2 Detune", "DETUNE", 2, "B"),
         ("LFO Rate", "RATE", 3, "A"), ("Freq Depth", "FREQ", 4, "A"), ("PW Depth", "PW", 5, "A"),
         ("Osc 1 Range", "FREQ 1", 7, "A"), ("Pulse Width", "PW", 8, "A"), ("Osc 2 Freq", "FREQ 2", 9, "A"),
         ("Cutoff", "FREQ", 10, "A"), ("Resonance", "RES", 11, "A"), ("Modulation", "MOD", 12, "A"),
         ("F Attack", "ATTACK", 13, "A"), ("F Decay", "DECAY", 14, "A"), ("F Sustain", "SUSTAIN", 15, "A"), ("F Release", "REL", 16, "A"),
         ("Attack", "ATTACK", 13, "B"), ("Decay", "DECAY", 14, "B"), ("Sustain", "SUSTAIN", 15, "B"), ("Release", "REL", 16, "B")]
# (pid, caption, column, row, (nth, of) for a choice key)
KEYS = [("Hold", "HOLD", 0, "a", None), ("Chord", "CHORD", 1, "a", None), ("Unison", "UNISON", 2, "a", None),
        ("LFO Wave", "SINE", 3, "a", (1, 4)), ("LFO Wave", "SQUARE", 3, "b", (2, 4)),
        ("Mod Freq 1", "OSC 1", 4, "a", None), ("Mod Freq 2", "OSC 2", 4, "b", None),
        ("Mod PW 1", "OSC 1", 5, "a", None), ("Mod PW 2", "OSC 2", 5, "b", None),
        ("LFO Wave", "S&H", 6, "a", (3, 4)), ("Mod Filter", "FILTER", 6, "b", None),
        ("Saw 1", "SAW", 7, "a", None), ("Pulse 1", "PULSE", 7, "b", None),
        ("Sync", "SYNC", 8, "a", None), ("F-Env", "F-ENV", 8, "b", None),
        ("Saw 2", "SAW", 9, "a", None), ("Pulse 2", "PULSE", 9, "b", None),
        ("Filter Osc 1", "OSC 1", 10, "a", None), ("Noise", "NOISE", 10, "b", None),
        ("Osc 2 Half", "HALF", 11, "a", None), ("Osc 2 Full", "FULL", 11, "b", None),
        ("4 Pole", "4 POLE", 12, "a", None), ("Track", "TRACK", 12, "b", None)]
HEAD_KEYS = [("Keyboard", "WHOLE", 560, (0, 3)), ("Keyboard", "DOUBLE", 624, (1, 3)), ("Keyboard", "SPLIT", 688, (2, 3))]
LAMPS = (44, 92)                    # the eight voice lamps: x, first y (spacing 26)

PAGES = [
    dict(id="JUMPZ", key=0, tab=0, sub="", compact=True, cols=[
        ("OSCILLATORS", "blue", [("Osc 2 Freq", "FREQ 2"), ("Pulse Width", "PULSE W"), ("Osc 2 Detune", "DETUNE"), ("Portamento", "PORTA")]),
        ("FILTER", "blue", [("Cutoff", "FREQ"), ("Resonance", "RES"), ("Modulation", "MOD"), ("F Decay", "F DECAY")]),
        ("ENVELOPES", "blue", [("F Attack", "F ATTACK"), ("F Sustain", "F SUSTAIN"), ("Attack", "ATTACK"), ("Release", "RELEASE")]),
        ("MAIN", "blue", [("LFO Rate", "LFO RATE"), ("Freq Depth", "LFO DEPTH"), ("Unison", "UNISON"), ("Volume", "VOLUME")])]),
    dict(id="OSC", key=1, tab=0, sub="two oscillators, sync and the mixer switches", cols=[
        ("OSC 1", "blue", [("Osc 1 Range", "FREQ 1"), ("Saw 1", "SAW"), ("Pulse 1", "PULSE"), ("Pulse Width", "PULSE W")]),
        ("OSC 2", "blue", [("Osc 2 Freq", "FREQ 2"), ("Osc 2 Detune", "DETUNE"), ("Saw 2", "SAW"), ("Pulse 2", "PULSE")]),
        ("SYNC", "blue", [("Sync", "SYNC"), ("F-Env", "F-ENV"), ("F-Env Depth", "ENV DEPTH"), ("Cross Mod", "CROSS MOD")]),
        ("MIXER", "blue", [("Filter Osc 1", "OSC 1"), ("Osc 2 Half", "OSC 2 HALF"), ("Osc 2 Full", "OSC 2 FULL"), ("Noise", "NOISE")])]),
    dict(id="FILTER", key=2, tab=0, sub="low-pass, two or four poles, and the two envelopes", cols=[
        ("FILTER", "blue", [("Cutoff", "FREQ"), ("Resonance", "RES"), ("Modulation", "MOD"), ("4 Pole", "4 POLE")]),
        ("TOUCH", "blue", [("Track", "TRACK"), ("Velocity", "VELOCITY"), ("Pressure", "PRESSURE"), ("Drift", "DRIFT")]),
        ("FILTER ENV", "blue", [("F Attack", "ATTACK"), ("F Decay", "DECAY"), ("F Sustain", "SUSTAIN"), ("F Release", "RELEASE")]),
        ("LOUDNESS", "blue", [("Attack", "ATTACK"), ("Decay", "DECAY"), ("Sustain", "SUSTAIN"), ("Release", "RELEASE")])]),
    dict(id="MOD", key=3, tab=0, sub="LFO, performance lever and bend", cols=[
        ("LFO", "blue", [("LFO Rate", "RATE"), ("LFO Wave", "WAVE"), ("Freq Depth", "FREQ DEPTH"), ("PW Depth", "PW DEPTH")]),
        ("LFO TO", "blue", [("Mod Freq 1", "OSC 1"), ("Mod Freq 2", "OSC 2"), ("Mod Filter", "FILTER"), ("Mod PW 1", "PW 1")]),
        ("LEVER", "blue", [("Lever Rate", "RATE"), ("Lever Depth", "DEPTH"), ("Lever To", "TO"), ("Mod PW 2", "PW 2")]),
        ("BEND", "blue", [("Bend Range", "RANGE"), ("Bend Osc 2 Only", "OSC 2 ONLY"), ("Transpose", "TRANSPOSE"), ("Master Tune", "TUNE")])]),
    dict(id="VOICES", key=4, tab=0, sub="voices, unison, chord, double and split", cols=[
        ("VOICES", "blue", [("Voices", "VOICES"), ("Unison", "UNISON"), ("Unison Spread", "SPREAD"), ("Portamento", "PORTA")]),
        ("KEYBOARD", "blue", [("Keyboard", "MODE"), ("Split Point", "SPLIT AT"), ("Lower Sound", "LOWER", dict(size=22)), ("Balance", "BALANCE")]),
        ("MEMORY", "blue", [("Hold", "HOLD"), ("Chord", "CHORD"), ("Voice Pan", "PAN"), ("Drift", "DRIFT")])],
        frames=[((946, 64, 1236, 620), "CHORD", "blue")],
        notes=[(962, 388, ["*Chord", "Hold two or more keys,", "switch CHORD on: one", "key then plays them.", "", "*Split / double", "The lower part is one", "of the programs."])]),
    dict(id="FX", key=5, tab=0, sub="our additions: the original had no effects", cols=[
        ("ROOM", "blue", [("Chorus", "CHORUS"), ("Reverb Mix", "REVERB"), ("Reverb Size", "SIZE"), ("Voice Pan", "PAN")]),
        ("ECHO", "blue", [("Echo Mix", "MIX"), ("Echo Time", "TIME"), ("Echo Repeat", "REPEAT"), ("Volume", "VOLUME")])],
        frames=[((644, 64, 1236, 620), "ADDED BY US", "blue")],
        notes=[(668, 130, ["*Chorus, echo and reverb are off in most programs.", "The original machine is dry and mono: set", "VOICE PAN to 0 for that."])]),
]
