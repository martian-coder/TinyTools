"""Score for the Telson SC-8 film: a dry, low bed (Em9 chords, 90 bpm) at one level the whole way, a click on every
operator action, a servo whine under every assembly that comes apart, a light tick for every foot that lands while the
robot walks, and for the strike a wind-up hiss, a whoosh and one low thud when the stinger stops.

    python run_sfx.py sims/scorpion-shared/score.py

Every time comes from ../scorpion2-film/timeline.json. The gait mirrors kin.js (walkK, phaseTable, footOf): the same
ramp, stride rate, duty and leg offsets, so each tick lands on the frame a foot touches down.
"""

import os

from sfx.score_kit import airy, bed, chords, hz, motor, rattle, thud
from sfx.synth import click, whoosh

TIMELINE = "../scorpion2-film/timeline.json"
OUT = os.path.join(os.environ.get("TEARDOWN_OUT", "teardown-out"), "scorpion2-score.wav")
TARGET_LUFS = -14.0
SEED = 29

CHORDS = chords("Em9:E2 B2 D3 F#3 G3/E1", "Cmaj7:C3 E3 G3 B3/C2", "Am9:A2 E3 G3 B3 C4/A1", "Bsus:B2 E3 F#3 A3/B1")
MOTIF = [(0.5, hz("B4")), (1.5, hz("G4")), (2.5, hz("F#4"))]
# kin.js: stride rate, duty, the tetrapod offsets for L1..L4 then R1..R4
FREQ = 1.3
DUTY = 0.6
OFFS = [((i + (0 if s > 0 else 1)) % 2) * 0.5 for s in (1, -1) for i in range(4)]


def smoother(x):
    u = min(1.0, max(0.0, x))
    return u * u * u * (u * (u * 6 - 15) + 10)


def walk_k(t, beats):
    on, last = 0, -9.0
    for e in beats:
        if e["op"] == "walk" and e["t"] <= t:
            on, last = (1 if e["a"] == "on" else 0), e["t"]
    k = smoother((t - last) / 1.2)
    return k if on else 1 - k


def touchdowns(dur, beats, dt=1 / 480):
    """every moment a foot ends its swing and lands, with how hard the robot is walking then"""
    out, phase, t = [], 0.0, 0.0
    prev = [((phase + o) % 1.0) < DUTY for o in OFFS]
    while t < dur:
        w = walk_k(t + dt / 2, beats)
        phase += FREQ * w * dt
        t += dt
        cur = [((phase + o) % 1.0) < DUTY for o in OFFS]
        for a, b in zip(prev, cur):
            if b and not a and w > 0.2:
                out.append((t, w))
        prev = cur
    return out


def score(mix, tl):
    dur = tl["duration"]
    beats = tl["beats"]
    left, right, low, drums = bed(dur, 90, CHORDS, MOTIF, motif_voice="epiano", kicks=(0, 2.5), snares=(), hats=8, swing=0.0, keys_vel=0.62, keys_lp=3000)
    mix.put_stereo(0, left, right, 0.11)
    mix.put(0, low, 0.12)
    mix.put(0, drums, 0.035)
    for e in beats:
        t = e["t"]
        mix.put(t, click(2600, 0.022), 0.055)
        if e["op"] == "isolate" and e["a"] in ("clawL", "tail", "legL2", "carapace", "sensors"):
            # the servos driving the assembly apart, under the 0.9 s ease
            mix.put(t + 0.05, motor(1.0, 260, 1700, 19), 0.022)
            mix.put(t + 0.15, rattle(0.7, 22, 3400, seed=int(t * 10)), 0.012)
        if e["op"] == "isolate" and e["a"] == "strike":
            # kin.strikeAt: the profile starts 0.5 s after the press; wind-up 0..0.6, the stab 0.6..0.85
            s0 = t + 0.5
            mix.put(s0, airy(0.6, 600, 1400, 0.5), 0.02)
            mix.put(s0 + 0.55, whoosh(0.4, 500, 3200), 0.05)
            mix.put(s0 + 0.85, thud(70, 0.06, 0.45), 0.1)
        if e["op"] == "display" and e["a"] == "exploded":
            mix.put(t, airy(1.1, 500, 1500, 0.6), 0.024)
            mix.put(t + 0.1, motor(0.9, 220, 1500, 15), 0.016)
        if e["op"] == "walk":
            mix.put(t, motor(1.2, 180, 1200, 12), 0.016)
    for t, w in touchdowns(dur - 0.2, beats):
        mix.put(t, click(1500, 0.018), 0.02 * w)
        mix.put(t, thud(140, 0.03, 0.12), 0.025 * w)
