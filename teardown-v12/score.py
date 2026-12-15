"""Score for the V12 teardown film: a cool chord bed at one level, a soft thump on every firing (one every 60° of
crank; the film turns the crank 240° a second, so four a second), an air under each camera move and a low hit when
the engine comes apart and when the section plane lands. Times mirror teardown-v12/main.js (BEAT, thetaAt).

    python run_sfx.py <path>/teardown-v12/score.py
"""

import os

from sfx.score_kit import airy, bed, chords, hz, thud
from sfx.synth import click

TIMELINE = "timeline.json"
OUT = os.path.join(os.environ.get("TEARDOWN_OUT", "teardown-out"), "v12-score.wav")
TARGET_LUFS = -14.0
SEED = 21

CHORDS = chords("Dm9:D2 A2 C3 E3 F3/D1", "Bbmaj7:Bb1 F2 A2 D3/Bb0", "Fmaj7:F2 C3 E3 A3/F1", "C6:C2 G2 A2 E3/C1")
MOTIF = [(0.5, hz("A4")), (1.5, hz("F4")), (2.5, hz("E4"))]


def firings(dur):
    # theta(t) = 30 + 240 t; a cylinder fires every 60° from theta = 30 (cylinder 1's TDC)
    out, n = [], 0
    while True:
        t = (60 * n) / 240
        if t >= dur:
            return out
        out.append(t)
        n += 1


def score(mix, tl):
    dur = tl["duration"]
    left, right, low, drums = bed(dur, 96, CHORDS, MOTIF, motif_voice="epiano", kicks=(0, 2.5), snares=(), hats=8, swing=0.0, keys_vel=0.7, keys_lp=3400)
    mix.put_stereo(0, left, right, 0.12)
    mix.put(0, low, 0.12)
    mix.put(0, drums, 0.035)
    for t in firings(dur - 0.2):
        mix.put(t, thud(58, 0.045, 0.25), 0.035)
    for t in (3.0, 5.5, 6.3):
        mix.put(t, airy(1.3, 600, 1500, 0.6), 0.02)
    mix.put(3.05, thud(44, 0.12, 0.6), 0.08)
    mix.put(7.4, thud(48, 0.1, 0.5), 0.07)
    for t in (3.9, 7.5):
        mix.put(t, click(2400, 0.025), 0.05)
