"""Score for the AERO-D9 film: a cool, slow bed (Dm9 chords, 80 bpm), a low hover hum whose pitch follows the stator
(it drops 40 % while the disc is exploded, as kin.js slows the stator), a click on every operator action, hydraulic
hiss and a lock thud for the cutaway, a swell into the core, a whoosh and staggered clunks as the seven layers
separate, and the same clunks in reverse as they seat again.

    python run_sfx.py sims/aero-d9-shared/score.py

Every time comes from ../aero-d9-film/timeline.json; the eases mirror kin.js (cutaway 2.4 s, exploded 2.6 s).
"""

import math
import os

from sfx.score_kit import airy, bed, chords, hiss, hz, motor, rumble, thud
from sfx.synth import click, riser, whoosh

TIMELINE = "../aero-d9-film/timeline.json"
OUT = os.path.join(os.environ.get("TEARDOWN_OUT", "teardown-out"), "aero-d9-score.wav")
TARGET_LUFS = -14.0
SEED = 9

CHORDS = chords("Dm9:D2 A2 C3 E3 F3/D1", "Bbmaj7:Bb2 D3 F3 A3/Bb1", "Fmaj9:F2 C3 E3 G3 A3/F1", "C6sus:C3 D3 G3 A3/C2")
MOTIF = [(0.5, hz("A4")), (1.5, hz("E4")), (2.5, hz("F4"))]


def smoother(x):
    u = min(1.0, max(0.0, x))
    return u * u * u * (u * (u * 6 - 15) + 10)


def toggle_k(key, t, beats, dur):
    on, last = 0, -9.0
    for e in beats:
        if e["op"] == "display" and e["a"] == key and e["t"] <= t:
            on, last = 1 - on, e["t"]
    k = smoother((t - last) / dur)
    return k if on else 1 - k


def score(mix, tl):
    dur = tl["duration"]
    beats = tl["beats"]
    left, right, low, drums = bed(dur, 80, CHORDS, MOTIF, motif_voice="epiano", kicks=(0,), snares=(), hats=4, swing=0.0, keys_vel=0.55, keys_lp=2600)
    mix.put_stereo(0, left, right, 0.1)
    mix.put(0, low, 0.11)
    mix.put(0, drums, 0.025)
    # the hover hum: the stator's whir, slowed while exploded
    mix.put(0, rumble(dur, lambda t: 62 * (1 - 0.4 * toggle_k("exploded", t, beats, 2.6)) * (1 + 0.01 * math.sin(2 * math.pi * 0.35 * t))), 0.05)
    on = {}
    for e in beats:
        t = e["t"]
        mix.put(t, click(2400, 0.022), 0.05)
        if e["op"] == "display":
            on[e["a"]] = not on.get(e["a"], False)
            st = on[e["a"]]
            if e["a"] == "cutaway":
                # hydraulic struts: hiss and pump under the 2.4 s ease, a lock thud at the end
                mix.put(t + 0.05, hiss(2.2, 4200), 0.014)
                mix.put(t + 0.1, motor(2.2, 140, 900, 9), 0.02)
                mix.put(t + 2.35, thud(85, 0.08, 0.4), 0.09)
            elif e["a"] == "exploded":
                mix.put(t, whoosh(1.6, 300 if st else 2200, 2600 if st else 300), 0.045)
                mix.put(t + 0.1, motor(2.3, 180, 1100, 12), 0.016)
                # the layers pass their gaps one after another as the ease runs
                for i in range(7):
                    tc = t + (0.6 + 0.28 * i if st else 2.55 - 0.05 * i)
                    mix.put(tc, thud(110 - 6 * i, 0.04, 0.2), 0.035 if st else 0.05)
                    mix.put(tc, click(1300 + 80 * i, 0.02), 0.02)
            elif e["a"] == "turntable":
                mix.put(t, motor(1.0, 120, 700, 6), 0.012)
            elif e["a"] == "labels":
                mix.put(t + 0.05, airy(0.5, 2400, 4800, 0.4), 0.01)
        if e["op"] == "isolate":
            if e["a"] in ("core", "coils"):
                mix.put(t, riser(1.2, 200, 1800), 0.018)
                mix.put(t + 0.9, thud(70, 0.1, 0.5), 0.05)
            else:
                mix.put(t, airy(0.8, 1800, 600, 0.5), 0.014)
