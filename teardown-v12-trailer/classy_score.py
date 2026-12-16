"""The teaser's soundtrack, take 3: a classy, music-led trailer score. Warm strings and a soft piano carry it; deep,
rounded hits (no cracks) mark the cards; soft whooshes ride the cuts; and a few smooth V12 pass-bys (a real Doppler
'zoom': the pitch falling as the car passes, highs rolled off with distance) appear only on the car shots. The master
is gentle: a slow bus compressor, a soft top end, a soft clipper. Every sound is synthesised here.

D minor. Build: Dm - Bb - F - C - A (the dominant, for the tension before the drop). After the drop at 25.0: a 132 bpm
groove under Dm - Bb - F - C, a soaring string line over the hero shot, and a D major (Picardy) chord for the title.

usage: python3 classy_score.py out.wav
"""

import sys
import wave

import numpy as np

SR = 48000
DUR = 55.0
N = int(DUR * SR)
rng = np.random.default_rng(7)
PAD = 8 * SR
music = np.zeros((N + PAD, 2))  # strings, piano, bass: one hall reverb
fx = np.zeros((N + PAD, 2))  # hits, whooshes: a darker, shorter room
car = np.zeros((N + PAD, 2))  # engine pass-bys: a little room only
drums = np.zeros((N + PAD, 2))


# ---------------------------------------------------------------- tools
def lp(x, fc, hp=0.0, order=2):
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = 1 / np.sqrt(1 + (f / fc) ** (2 * order))
    if hp:
        g = g / np.sqrt(1 + (hp / np.maximum(f, 1e-3)) ** (2 * order))
    return np.fft.irfft(X * (g[:, None] if X.ndim == 2 else g), n=len(x), axis=0)


def st(x, pan=0.0):
    return x[:, None] * np.array([[np.sqrt((1 - pan) / 2) * 1.41, np.sqrt((1 + pan) / 2) * 1.41]])


def put(bus, x, at, g=1.0):
    if x.ndim == 1:
        x = st(x)
    i = int(at * SR)
    if i < 0:
        x, i = x[-i:], 0
    m = min(len(x), len(bus) - i)
    bus[i : i + m] += g * x[:m]


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}
NOTE.update({"Bb": 10, "Eb": 3})


def m(name):
    """'D4' -> midi"""
    return 12 * (int(name[-1]) + 1) + NOTE[name[:-1]]


def adsr(n, a, r, sus=1.0):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-3)) ** 1.5
    tail = (n / SR) - t
    return e * np.minimum(1, tail / max(r, 1e-3)) ** 1.2 * sus


def hall(x, secs, mix, bright=5000, seed=3, pre=0.02):
    n = int(secs * SR)
    t = np.arange(n) / SR
    r = np.random.default_rng(seed)
    ir = r.standard_normal((n, 2)) * np.exp(-6.9 * t / secs)[:, None]
    ir[: int(pre * SR)] = 0
    # the tail darkens as it decays
    ir = 0.6 * lp(ir, bright) + 0.4 * lp(ir, bright / 3) * np.exp(-t / (secs / 3))[:, None]
    ir /= np.sqrt((ir**2).sum(0))
    nfft = 1 << (len(x) + n - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, nfft, axis=0) * np.fft.rfft(ir, nfft, axis=0), nfft, axis=0)[: len(x)]
    return x * (1 - mix) + y * mix * 3.0


# ---------------------------------------------------------------- instruments
def strings(notes, dur, g=1.0, att=0.9, rel=1.6, bright=2200, spread=0.6, vib=0.004):
    """a warm string section: five detuned saws per note, a slow bow, gentle vibrato, a soft top"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    o = np.zeros((n, 2))
    for k, mm in enumerate(notes):
        f0 = hz(mm)
        for v, det in enumerate((-9, -4, 0, 4, 9)):
            f = f0 * 2 ** (det / 1200) * (1 + vib * np.sin(2 * np.pi * (4.8 + 0.3 * v) * t + rng.uniform(0, 6)))
            ph = np.cumsum(f) / SR + rng.uniform(0, 1)
            saw = 2 * (ph % 1) - 1
            pan = spread * ((v - 2) / 2) * (1 if k % 2 else -1)
            o += st(saw, pan) * 0.2
    o = lp(o, bright, hp=60)
    return o * adsr(n, att, rel)[:, None] * g / max(1, len(notes)) ** 0.5


def piano(mm, dur=4.0, g=1.0, pan=0.0):
    """a soft felt piano: inharmonic partials, highs dying first, a padded hammer"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = hz(mm)
    x = np.zeros(n)
    for k in range(1, 9):
        fk = f0 * k * np.sqrt(1 + 0.0004 * k * k)
        if fk > 9000:
            break
        x += np.sin(2 * np.pi * fk * t + rng.uniform(0, 6)) * (1 / k**1.6) * np.exp(-t * (0.9 + 0.7 * k))
    x *= np.minimum(1, t / 0.006)
    x = lp(x, 3200)
    return st(x * g * 0.5, pan)


def bass(mm, dur, g=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(mm)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t)
    return st(lp(x, 900) * adsr(n, 0.05, 0.4) * g * 0.5)


def boom(g=1.0, f0=58, f1=30, dec=2.6):
    """a deep, round cinematic hit: a falling sub sine plus a dark thud of noise, no crack"""
    n = int((dec * 2.2) * SR)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / 0.25)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / dec) * np.minimum(1, t / 0.008)
    th = lp(rng.standard_normal(n), 320) * np.exp(-t / 0.18) * np.minimum(1, t / 0.01) * 2.2
    body = lp(rng.standard_normal(n), 1400, hp=200) * np.exp(-t / 0.09) * np.minimum(1, t / 0.012) * 0.25
    return st((s + th + body) * g * 0.9)


def whoosh(dur=1.0, g=1.0, peak=0.7, pan0=-0.6, pan1=0.6, hi=3200):
    """air moving past: noise swelling to a peak and falling, brighter at the peak, sweeping across"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    k = t / dur
    e = np.where(k < peak, (k / peak) ** 2.2, ((1 - k) / (1 - peak)) ** 1.6)
    nz = rng.standard_normal(n)
    dark = lp(nz, hi / 4, hp=120)
    brt = lp(nz, hi, hp=500)
    x = dark * (1 - e) * 0.6 + brt * e
    x *= e
    pan = pan0 + (pan1 - pan0) * (0.5 - 0.5 * np.cos(np.pi * k))
    L = x * np.sqrt((1 - pan) / 2) * 1.41
    R = x * np.sqrt((1 + pan) / 2) * 1.41
    return np.stack([L, R], 1) * g * 0.35


def reverse_swell(dur=1.2, g=1.0, mm=m("D3")):
    """a reversed-cymbal-and-string swell that sucks into the next cut"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    e = (t / dur) ** 3
    x = lp(rng.standard_normal(n), 2400, hp=300) * e * 0.5
    f = hz(mm)
    x += (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t)) * e * 0.4
    x *= np.minimum(1, (dur - t) / 0.01)
    return st(x * g)


def v12(rpm, g=1.0):
    """a smooth V12 at a given rpm curve (array, per sample): crank orders 3, 6 (the firing note), 9, 12, a hint of
    half-order rasp, warmed by a soft saturator and a gentle top; returns mono"""
    cr = rpm / 60.0
    ph = 2 * np.pi * np.cumsum(cr) / SR
    n = len(rpm)
    jit = 1 + 0.06 * lp(rng.standard_normal(n), 30)
    x = (
        0.18 * np.sin(1.5 * ph)
        + 0.32 * np.sin(3 * ph + 0.3)
        + 1.00 * np.sin(6 * ph)
        + 0.30 * np.sin(9 * ph + 1.1)
        + 0.42 * np.sin(12 * ph + 0.5)
        + 0.10 * np.sin(18 * ph + 2.0)
    ) * jit
    x += 0.08 * lp(rng.standard_normal(n), 2500, hp=400) * (1 + np.sin(6 * ph))
    x = np.tanh(1.4 * x) / 1.4
    return lp(x, 4200, hp=70) * g


def passby(at, dur=4.0, rpm0=8200, rpm1=9800, d=7.0, v=72.0, g=1.0, left_to_right=True, shift=None):
    """a car passing the camera at time `at` (the closest point at the middle): Doppler pitch, 1/r level, air
    absorption that rolls off the highs with distance, a pan sweep, and the rpm climbing through the gear"""
    n = int(dur * SR)
    t = np.arange(n) / SR - dur / 2
    x_ = v * t
    r = np.sqrt(d * d + x_ * x_)
    vr = v * x_ / r  # >0 receding
    dop = 343.0 / (343.0 + vr)
    k = np.arange(n) / n
    rpm = rpm0 + (rpm1 - rpm0) * k
    if shift is not None:  # a quick upshift: rpm drops then climbs again
        s = np.clip((k - shift) / 0.04, 0, 1)
        rpm = rpm - 1500 * s * np.exp(-np.maximum(k - shift, 0) / 0.18)
    y = v12(rpm * dop)
    near = d / r
    y = y * (0.35 + 0.65 * near) + 0 * y
    # air absorption: blend toward a darker copy when far
    dark = lp(y, 1100)
    y = dark + (y - dark) * near**1.5
    amp = near**1.15 * np.minimum(1, (k / 0.12)) * np.minimum(1, (1 - k) / 0.2)
    y *= amp
    pan = np.clip(x_ / (np.abs(x_) + d), -1, 1) * (1 if left_to_right else -1)
    L = y * np.sqrt((1 - pan) / 2) * 1.41
    R = y * np.sqrt((1 + pan) / 2) * 1.41
    o = np.stack([L, R], 1)
    put(car, o, at - dur / 2, g * 0.55)


def kick(g=1.0):
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    f = 46 + 70 * np.exp(-t / 0.04)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.28) * np.minimum(1, t / 0.003)
    return st(lp(x, 500) * g)


def tom(g=1.0, f0=92):
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    f = f0 * (1 + 0.3 * np.exp(-t / 0.05))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.35) + lp(rng.standard_normal(n), 700) * np.exp(-t / 0.06) * 0.5
    return st(lp(x * np.minimum(1, t / 0.004), 1200) * g)


def shaker(g=1.0, pan=0.3):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    x = lp(rng.standard_normal(n), 7000, hp=4000) * np.sin(np.pi * t / t[-1]) ** 2
    return st(x * g, pan)


def shimmer(dur, g=1.0, notes=(m("A5"), m("D6"), m("E6"), m("F6"))):
    """soft glass bells glinting with the light bar"""
    o = np.zeros((int(dur * SR) + SR, 2))
    for i, mm in enumerate(notes * 3):
        at = i * dur / (len(notes) * 3)
        n = int(1.0 * SR)
        t = np.arange(n) / SR
        f = hz(mm)
        x = (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 6)) * np.exp(-t * 3)
        x *= np.minimum(1, t / 0.004)
        put(o, st(x, 0.7 * np.sin(i * 1.7)), at, 0.18)
    return o * g


# ---------------------------------------------------------------- the score
D = {
    "Dm": ["D3", "A3", "D4", "F4", "A4"],
    "Dm9": ["D3", "A3", "E4", "F4", "A4"],
    "Bb": ["Bb2", "F3", "D4", "F4", "Bb4"],
    "F": ["F2", "C3", "A3", "C4", "F4"],
    "C": ["C3", "G3", "E4", "G4", "C5"],
    "A": ["A2", "E3", "C#4", "E4", "A4"],
    "Dmaj": ["D3", "A3", "D4", "F#4", "A4", "D5"],
}


def chord(name, at, dur, g=1.0, **kw):
    put(music, strings([m(x) for x in D[name]], dur + 1.6, g, **kw), at)


# --- A: cold open 0-3 (dark air, a glint of glass with the light bar, the first card lands softly)
chord("Dm9", 0.0, 8.0, 0.55, att=2.5, bright=1400)
put(music, bass(m("D2"), 8.0, 0.5), 0.0)
put(fx, whoosh(1.6, 0.5, 0.75, 0.4, -0.4, 2200), -0.4)
put(music, shimmer(0.9, 0.9), 0.08)
put(fx, boom(0.55, 52, 32, 2.2), 1.0)
put(music, piano(m("D4"), 5.0, 0.9), 1.0)
put(music, piano(m("A4"), 4.5, 0.55, 0.2), 1.75)

# --- B: the car reveal 3-8 (the theme on piano; the first pass-by, left to right, closest at 5.1)
put(fx, whoosh(1.1, 0.6, 0.8, -0.5, 0.5), 2.2)
put(fx, boom(0.45, 60, 34, 1.8), 3.0)
THEME = [("A4", 0.0), ("D5", 0.6), ("E5", 1.2), ("F5", 1.8), ("E5", 2.7), ("D5", 3.3), ("C5", 3.9), ("A4", 4.5)]
for nm, dt in THEME:
    put(music, piano(m(nm), 3.5, 0.7, 0.15), 3.05 + dt)
passby(5.1, 4.2, 7800, 9600, d=6.0, v=68, g=0.9, left_to_right=True, shift=0.62)

# --- C: ONE ENGINE. (8.0) and the intake trumpets 9.3-14
put(fx, boom(0.6, 56, 30, 2.6), 8.0)
chord("Bb", 8.0, 6.0, 0.6, att=0.4)
put(music, bass(m("Bb1"), 6.0, 0.55), 8.0)
put(fx, whoosh(0.9, 0.5, 0.82, 0.6, -0.6, 2800), 8.55)
put(fx, boom(0.3, 70, 40, 1.0), 9.3)
CELLO = [("D4", 9.3, 1.2), ("F4", 10.5, 1.2), ("E4", 11.7, 0.8), ("D4", 12.5, 1.5)]
for nm, at, du in CELLO:
    put(music, strings([m(nm) - 12], du + 0.6, 0.55, att=0.25, rel=0.6, bright=1600, spread=0.2), at)

# --- D: TWELVE CYLINDERS. (14.0), the bullet-time orbit 15.3-19.8, the top-down 19.8
put(fx, boom(0.6, 54, 30, 2.6), 14.0)
chord("F", 14.0, 5.8, 0.62, att=0.5)
put(music, bass(m("F1"), 5.8, 0.55), 14.0)
put(fx, reverse_swell(1.2, 0.5, m("F3")), 14.1)
put(fx, boom(0.4, 62, 34, 1.6), 15.3)
# the orbit: a slow, distant pass-by (the bullet-time feel), right to left
passby(17.6, 4.6, 6200, 7400, d=11.0, v=34, g=0.6, left_to_right=False)
for nm, dt in [("F5", 0.0), ("A5", 1.4), ("G5", 2.4), ("E5", 3.4)]:
    put(music, piano(m(nm), 3.2, 0.45, -0.2), 15.4 + dt)
put(fx, boom(0.42, 58, 32, 1.8), 19.8)
chord("C", 19.8, 2.0, 0.6, att=0.3)
put(music, bass(m("C2"), 2.0, 0.5), 19.8)

# --- E: 13,000 RPM. (21.8) the build: the dominant, a string crescendo, a slow heartbeat, an engine revving up
put(fx, boom(0.55, 54, 30, 2.0), 21.8)
n = int(2.8 * SR)
cres = strings([m(x) for x in D["A"]] + [m("A5")], 2.8, 0.75, att=2.4, rel=0.05, bright=3000)
put(music, cres, 21.8)
put(music, bass(m("A1"), 2.8, 0.6), 21.8)
tt = np.arange(n) / SR
rpm = 5200 + 7400 * (tt / 2.8) ** 1.6
rev = v12(rpm, 0.5) * np.minimum(1, tt / 0.6) * (tt / 2.8) ** 0.8
put(car, st(rev), 21.8, 0.55)
for at in (23.0, 23.5, 24.0, 24.35):
    put(drums, kick(0.5 + 0.12 * (at - 23)), at)
put(fx, reverse_swell(1.0, 0.65, m("A2")), 23.6)

# --- F: the drop 25.0-38 (132 bpm; Dm - Bb - F - C, two beats per chord change of a bar each)
BPM = 132
B = 60 / BPM
BAR = 4 * B
put(fx, boom(1.0, 60, 28, 3.0), 25.0)
put(fx, whoosh(0.7, 0.5, 0.3, -0.3, 0.3, 3000), 24.95)
prog = ["Dm", "Bb", "F", "C"]
ROOTS = {"Dm": "D2", "Bb": "Bb1", "F": "F2", "C": "C2", "A": "A1"}
t0 = 25.0
bar = 0
while t0 + bar * BAR < 45.0:
    at = t0 + bar * BAR
    name = prog[(bar // 1) % 4]
    du = min(BAR, 45.0 - at)
    hero = at >= 38.0
    chord(name, at, du, 0.6 if not hero else 0.68, att=0.12, rel=0.5, bright=2600 if not hero else 3000)
    # the low string ostinato: eighths on the root, accent on the beat
    for e in range(8):
        et = at + e * B / 2
        if et >= 45.0:
            break
        rm = m(ROOTS[name]) + (12 if e % 4 == 2 else 0)
        put(music, strings([rm], B / 2 * 0.9, 0.42 if e % 2 == 0 else 0.3, att=0.01, rel=0.08, bright=1300, spread=0.1), et)
    # drums: a soft, deep groove
    for bt in range(4):
        btt = at + bt * B
        if btt >= 45.0:
            break
        if bt in (0, 2):
            put(drums, kick(0.75), btt)
        if bt == 3:
            put(drums, tom(0.4, 86), btt + B / 2)
        put(drums, shaker(0.05, 0.35), btt + B / 2)
        put(drums, shaker(0.03, -0.35), btt)
    bar += 1

# soft hits and whooshes on the montage cuts
CUTS = [26.3, 27.4, 28.6, 29.6, 31.0, 32.4, 33.6, 35.0, 36.3]
for i, c in enumerate(CUTS):
    put(fx, boom(0.32, 66, 38, 0.9), c)
    put(fx, whoosh(0.5, 0.35, 0.85, -0.5 if i % 2 else 0.5, 0.5 if i % 2 else -0.5, 2600), c - 0.43)
# the car shots in the montage get pass-bys: 29.6-31.0 and 35.0-36.3
passby(30.2, 2.8, 8800, 10400, d=5.5, v=80, g=0.75, left_to_right=True)
passby(35.6, 2.6, 9000, 10600, d=5.0, v=84, g=0.75, left_to_right=False)

# --- G: the hero 38-45: a soaring string line over the groove, the engine singing underneath
put(fx, boom(0.7, 58, 30, 2.4), 38.0)
put(fx, reverse_swell(0.9, 0.4, m("D3")), 37.1)
SOAR = [("A5", 38.0, 1.8), ("D6", 39.8, 1.8), ("C6", 41.6, 0.9), ("Bb5", 42.5, 0.9), ("A5", 43.4, 1.6)]
for nm, at, du in SOAR:
    put(music, strings([m(nm), m(nm) - 12], du + 0.5, 0.42, att=0.2, rel=0.5, bright=3400, spread=0.5, vib=0.006), at)
n = int(7.0 * SR)
tt = np.arange(n) / SR
rpm = 6800 + 1200 * np.sin(2 * np.pi * tt / 7.0 - 1.2) + 1800 * (tt / 7) ** 2
hum = v12(rpm, 0.22) * np.minimum(1, tt / 1.2) * np.minimum(1, (7 - tt) / 0.6)
put(car, st(hum), 38.0, 0.5)

# --- H: the title 45: the last pass-by lands on a big, warm boom and a D major chord
passby(44.75, 3.0, 9000, 11200, d=5.0, v=90, g=0.85, left_to_right=True)
put(fx, reverse_swell(1.3, 0.6, m("D3")), 43.7)
put(fx, boom(1.0, 56, 27, 3.4), 45.0)
put(music, strings([m(x) for x in D["Dmaj"]] + [m("F#5")], 9.0, 0.8, att=0.15, rel=4.0, bright=3000), 45.0)
put(music, bass(m("D1") + 12, 8.0, 0.7), 45.0)
put(music, piano(m("D5"), 5.0, 0.6), 45.05)
put(music, piano(m("F#5"), 5.0, 0.4, 0.2), 45.1)
put(music, piano(m("A5"), 5.0, 0.35, -0.2), 45.15)

# --- I: COMING SOON 50-55: the theme once more, quietly, and a last low note
put(fx, boom(0.35, 50, 30, 2.5), 50.0)
for nm, dt in THEME[:5]:
    put(music, piano(m(nm), 4.0, 0.45, 0.1), 50.1 + dt * 0.9)
put(music, piano(m("D3"), 4.0, 0.5), 52.6)
put(music, bass(m("D2"), 2.4, 0.35), 52.6)

# ---------------------------------------------------------------- mix and master
music = hall(music, 3.6, 0.32, 5200, seed=3)
fx = hall(fx, 2.4, 0.28, 3000, seed=9)
car = hall(car, 1.2, 0.14, 4000, seed=11)
drums = hall(drums, 1.0, 0.12, 3000, seed=13)
mix = music * 1.0 + fx * 1.0 + car * 0.9 + drums * 0.8
mix = mix[:N]

# the silent beat before the drop: 24.60-25.00, with 6 ms edges
tt = np.arange(N) / SR
gate = np.clip((24.60 - tt) / 0.006, 0, 1) + np.clip((tt - 24.995) / 0.006, 0, 1)
mix *= np.clip(gate, 0, 1)[:, None]

# a slow bus compressor (2:1 above the threshold, 30 ms attack, 400 ms release), then a soft top and a soft clipper
lvl = np.sqrt(np.maximum(lp(np.mean(mix**2, 1), 8), 0))
lvl = np.maximum(lvl, 1e-6)
thr = np.percentile(lvl, 85)
gr = np.where(lvl > thr, (thr / lvl) ** 0.5, 1.0)
a_att, a_rel = np.exp(-1 / (0.03 * SR)), np.exp(-1 / (0.4 * SR))
cur = 1.0
blk = 64  # gain is computed per 64-sample block, then interpolated smoothly (stepping it would buzz at 750 Hz)
cs = []
for i in range(0, len(gr), blk):
    g_ = gr[i : i + blk].min()
    a = a_att**blk if g_ < cur else a_rel**blk
    cur = a * cur + (1 - a) * g_
    cs.append(cur)
sm = np.interp(np.arange(len(gr)), np.arange(len(cs)) * blk + blk / 2, cs)
sm = lp(sm, 20)
mix *= sm[:, None]
# the arc of the trailer, as a fader: intimate at the start, opening at the drop, biggest at the title
KEYS = [(0, -6.5), (14.0, -5.0), (21.8, -4.0), (24.5, 0.0), (25.0, 0.0), (37.9, -0.5), (38.0, 0.5), (44.9, 1.5),
        (45.0, 2.0), (49.5, 0.5), (50.0, -2.0), (55.0, -3.0)]
fad = 10 ** (np.interp(tt, [k[0] for k in KEYS], [k[1] for k in KEYS]) / 20)
mix *= fad[:, None]
mix = lp(mix, 13000, hp=28)
mix /= np.abs(mix).max() / 0.6
mix = np.tanh(mix * 1.3) / np.tanh(1.3) * 0.89
# fade the very end
mix *= np.clip((DUR - tt) / 1.2, 0, 1)[:, None]

w = wave.open(sys.argv[1], "wb")
w.setnchannels(2)
w.setsampwidth(2)
w.setframerate(SR)
w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
w.close()
print("wrote", sys.argv[1])
