"""The teaser's soundtrack, take 2: no engine recordings. A robot-transformation sound world: servos whining up and
down, ratchets, gear trains, hydraulic hisses, metal locking into place and big ringing impacts, over a dark trailer
score (a sub drone, braams, a riser, a heartbeat and, after the drop, a driving low ostinato). Every sound is
synthesised here, cut to the picture's shot list.

usage: python3 robot_sound.py out.wav
"""

import sys
import wave

import numpy as np

SR = 48000
DUR = 55.0
N = int(DUR * SR)
rng = np.random.default_rng(23)
out = np.zeros((N + 8 * SR, 2))


# ---------------------------------------------------------------- tools
def lp(x, fc, hp=0.0):
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = 1 / np.sqrt(1 + (f / fc) ** 4)
    if hp:
        g = g / np.sqrt(1 + (hp / np.maximum(f, 1e-3)) ** 4)
    return np.fft.irfft(X * (g[:, None] if X.ndim == 2 else g), n=len(x), axis=0)


def env(n, a, d):
    t = np.arange(n) / SR
    return (1 - np.exp(-t / max(a, 1e-4))) * np.exp(-t / d)


def st(x, pan=0.0):
    """mono to stereo, pan -1..1"""
    return x[:, None] * np.array([[np.sqrt((1 - pan) / 2) * 1.41, np.sqrt((1 + pan) / 2) * 1.41]])


def reverb(x, secs=2.2, mix=0.3, seed=5):
    n = int(secs * SR)
    t = np.arange(n) / SR
    ir = np.random.default_rng(seed).standard_normal((n, 2)) * np.exp(-6.9 * t / secs)[:, None]
    ir = lp(ir, 6000)
    ir /= np.sqrt((ir**2).sum(0))
    L = len(x) + n
    nfft = 1 << (L - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, nfft, axis=0) * np.fft.rfft(ir, nfft, axis=0), nfft, axis=0)[: len(x) + n]
    o = np.zeros((len(x) + n, 2))
    o[: len(x)] += x * (1 - mix)
    return o + y * mix * 2.5


def add(*xs):
    """sum sounds of different lengths"""
    o = np.zeros((max(len(x) for x in xs), 2))
    for x in xs:
        o[: len(x)] += x
    return o


def put(x, at, g=1.0):
    i = int(at * SR)
    if i < 0:
        x, i = x[-i:], 0
    m = min(len(x), len(out) - i)
    out[i : i + m] += g * x[:m]


# ---------------------------------------------------------------- the robot kit
def servo(f0, f1, dur, g=1.0, buzz=140, pan=0.0):
    """an electric servo: a whining motor gliding in pitch, its gear teeth buzzing, rising then settling"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    k = t / dur
    f = f0 * (f1 / f0) ** (0.5 - 0.5 * np.cos(np.pi * k))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * 0.5 + np.sin(2 * ph) * 0.25 + np.sin(3.01 * ph) * 0.12
    x *= 0.7 + 0.3 * np.sign(np.sin(2 * np.pi * np.cumsum(buzz * f / f0) / SR))  # gear-tooth chatter
    x += lp(rng.standard_normal(n), 5000, hp=1500) * 0.08
    x *= np.sin(np.pi * np.clip(k * 1.0, 0, 1)) ** 0.6
    return st(lp(x, 4500) * g, pan)


def clank(g=1.0, base=1.0, ring=0.25, pan=0.0, seed=0):
    """metal on metal: an inharmonic ringing plate, struck"""
    r = np.random.default_rng(seed)
    n = int((ring * 4 + 0.2) * SR)
    t = np.arange(n) / SR
    x = r.standard_normal(n) * np.exp(-t / 0.004) * 0.8
    for fr, a, d in ((231, 0.8, 1.0), (547, 0.6, 0.7), (1033, 0.45, 0.5), (1789, 0.3, 0.35), (2611, 0.22, 0.25), (3907, 0.12, 0.15)):
        x += a * np.sin(2 * np.pi * fr * base * r.uniform(0.97, 1.03) * t + r.uniform(0, 6)) * np.exp(-t / (ring * d))
    return st(x * g, pan)


def thud(g=1.0, f0=55, d=0.35):
    n = int((d * 5) * SR)
    t = np.arange(n) / SR
    f = f0 * (1 + 1.2 * np.exp(-t / 0.03))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, d)
    x += lp(rng.standard_normal(n), 900) * env(n, 0.001, 0.03) * 0.5
    return st(x * g)


def ratchet(clicks=8, rate=14.0, g=1.0, pan=0.0, seed=0):
    r = np.random.default_rng(seed)
    n = int((clicks / rate + 0.2) * SR)
    y = np.zeros(n)
    m = int(0.05 * SR)
    tt = np.arange(m) / SR
    for k in range(clicks):
        c = r.standard_normal(m) * np.exp(-tt / 0.003) * 0.6
        for f, a in ((2900, 0.5), (4700, 0.35), (6900, 0.2)):
            c += a * np.sin(2 * np.pi * f * r.uniform(0.97, 1.03) * tt) * np.exp(-tt / 0.012)
        i = int(k / rate * SR)
        y[i : i + m] += c[: len(y[i : i + m])]
    return st(y * g, pan)


def hiss(dur=0.6, g=1.0, pan=0.0):
    n = int(dur * SR)
    x = lp(rng.standard_normal(n), 9000, hp=2500) * env(n, 0.005, dur / 3)
    return st(x * g, pan)


def gears(dur=1.0, rate=38, g=1.0, pan=0.0):
    """a gear train spinning: a rapid regular tick over a low grind"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    tick = (np.sin(2 * np.pi * rate * t) > 0.96).astype(float)
    x = lp(tick, 6000, hp=1200) * 2 + lp(rng.standard_normal(n), 400) * 0.5
    x *= np.sin(np.pi * t / dur) ** 0.7
    return st(x * g, pan)


def lock(at, g=1.0, pan=0.0, seed=0, big=False):
    """one part transforming into place: servo up, ratchet, a hiss, the clank and a thud as it seats"""
    r = np.random.default_rng(seed)
    s = r.uniform(0.25, 0.45)
    put(servo(r.uniform(300, 500), r.uniform(900, 1500), s + 0.1, 0.35, pan=pan), at - s)
    put(ratchet(int(r.integers(4, 8)), r.uniform(16, 24), 0.4, pan, seed), at - 0.18)
    put(hiss(0.5, 0.25, -pan), at - 0.02)
    put(reverb(clank(1.0, r.uniform(0.85, 1.2), 0.35 if not big else 0.8, pan, seed), 1.6, 0.25), at, g)
    put(thud(0.9 if not big else 1.6, 50 if big else 70), at, g)


def braam(g=1.0, f0=36.7, dur=4.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = sum(np.sign(np.sin(2 * np.pi * f0 * m * t + p)) for m, p in ((1, 0), (1.5, 1), (2.003, 2), (2.997, 3), (4.01, 1.5))) * 0.12
    x = lp(x, 300 + 600 * np.exp(-0.0)) * env(n, 0.05, dur / 3)
    sub = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 1.5 * np.exp(-t / 0.05))) / SR) * env(n, 0.003, 1.3)
    return st((x + sub) * g)


def riser(dur, g=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    k = t / dur
    x = lp(rng.standard_normal(n) * k**2, 8000) * 0.5
    x += np.sin(2 * np.pi * np.cumsum(90 * 2 ** (3.5 * k**1.6)) / SR) * k**2.2 * 0.4
    return st(x * g)


# ---------------------------------------------------------------- the build (0-25 s)
t25 = np.arange(int(25 * SR)) / SR
drone = np.sin(2 * np.pi * 36.7 * t25) * 0.5 + np.sin(2 * np.pi * 55.0 * t25 + 1) * 0.3 + lp(rng.standard_normal(len(t25)), 180) * 0.7
drone *= np.clip(t25 / 2, 0, 1) * (0.55 + 0.45 * np.clip((t25 - 10) / 13, 0, 1)) * (1 - 0.65 * np.clip((t25 - 22) / 0.3, 0, 1))
put(st(drone), 0, 0.12)
for at, g in ((1.0, 0.6), (8.0, 0.85), (14.0, 0.9), (21.8, 1.0)):  # the title cards
    put(reverb(braam(g), 3, 0.3), at, 0.3)

# 0.0 cold open: the nose in the dark, the light bar strobing: an electric buzz, a servo waking, a clank
n = int(1.0 * SR)
tt = np.arange(n) / SR
buzz = np.sign(np.sin(2 * np.pi * 100 * tt)) * (0.55 + 0.45 * np.sign(np.sin(tt / 1.0 * 40 * 2 * np.pi / (2 * np.pi))))
put(st(lp(buzz, 1800) * np.clip(tt / 0.05, 0, 1) * np.clip((1.0 - tt) / 0.1, 0, 1) * 0.25), 0.0)
put(reverb(servo(140, 520, 0.8, 0.35), 2, 0.3), 0.1)
lock(0.85, 0.4, seed=2)

# 3.0: the car in the dark. A relay clunks the light on; the machine wakes, servos stretching
put(reverb(clank(0.8, 0.7, 0.5, 0, 1), 2.5, 0.35), 3.0, 0.5)
put(thud(1.0, 45), 3.0, 0.5)
for k, (at, a, b, p) in enumerate(((3.8, 180, 420, -0.4), (5.1, 220, 520, 0.4), (6.4, 160, 380, -0.2))):
    put(reverb(servo(a, b, 1.1, 0.3, pan=p), 2, 0.3), at)
    put(ratchet(5, 12, 0.18, p, k), at + 0.9)
# 9.3: the trumpets: gears turning, a sweep across the row
put(reverb(gears(4.4, 30, 0.25, -0.3), 2, 0.3), 9.5)
put(reverb(servo(260, 700, 2.0, 0.25, pan=0.5), 2, 0.3), 10.9)
for k, at in enumerate((10.3, 11.4, 12.6)):
    put(clank(0.25, 1.4, 0.2, (-1) ** k * 0.5, 10 + k), at)
# 15.3: bullet time: parts unlocking one after another, then time slowing as the camera orbits
for k, at in enumerate((15.45, 15.7, 15.9, 16.2, 16.4, 16.75)):
    lock(at, 0.3, pan=(-1) ** k * 0.6, seed=20 + k)
put(reverb(servo(120, 60, 3.0, 0.3), 3, 0.5), 16.7)
put(reverb(riser(2.6), 2, 0.3)[::-1], 17.2, 0.12)  # a reversed swell into the top-down
# 19.8: the top-down: a great plate ringing
put(reverb(clank(0.7, 0.42, 1.4, 0, 31), 4, 0.5), 19.8, 0.22)
put(thud(1.2, 40, 0.5), 19.8, 0.28)
# 21.8 riser; 23.0 one cylinder: a heartbeat and one deep pneumatic slam in slow motion
put(riser(2.8), 21.8, 0.14)
for b in range(2):
    for dt, v in ((0, 1.0), (0.24, 0.6)):
        put(thud(0.55 * v, 46, 0.12), 23.05 + b * 0.72 + dt)
put(reverb(add(thud(1.4, 38, 0.8), clank(0.5, 0.5, 0.9, 0, 3)), 3.5, 0.45), 24.05, 0.18)

# ---------------------------------------------------------------- the drop (25-38 s): transformation on every cut
CUTS = [25.0, 26.3, 27.4, 28.6, 29.6, 31.0, 32.4, 33.6, 35.0, 36.3]
put(reverb(braam(1.6, 32.7, 5), 3, 0.3), 25.0, 0.6)
for k, at in enumerate(CUTS):
    lock(at, 0.9 if k else 1.2, pan=(-1) ** k * 0.35, seed=40 + k, big=k in (0, 9))
# 26.3: the engine bursting apart: a scatter of parts unlocking
for k in range(9):
    at = 26.32 + k * 0.07 + rng.uniform(0, 0.03)
    put(clank(0.35, rng.uniform(0.9, 1.6), 0.18, rng.uniform(-0.9, 0.9), 60 + k), at)
put(hiss(0.9, 0.5), 26.3)
# 36.3: slamming back together: converging ratchets into one huge lock
put(ratchet(14, 22, 0.5, -0.5, 70), 36.3)
put(ratchet(14, 26, 0.5, 0.5, 71), 36.32)
put(reverb(add(clank(1.4, 0.6, 1.0, 0, 72), thud(1.8, 40, 0.6)), 3.0, 0.35), 37.05, 0.8)
# running shots: the machine at work, a mechanical pulse instead of an engine
for a, b in ((27.4, 28.6), (29.6, 31.0), (31.0, 32.4), (33.6, 35.0)):
    put(gears(b - a, 52, 0.35, 0.0), a)
    put(servo(600, 1400, b - a, 0.2), a)

# the score after the drop: a driving low ostinato in D minor, 132 bpm sixteenths
bpm = 132
step = 60 / bpm / 4
notes = [38, 38, 50, 38, 38, 48, 38, 45]  # D2 D2 D3 D2 D2 C3 D2 A2
t0, t1 = 25.0, 45.0
k = 0
at = t0
while at < t1:
    m = notes[k % len(notes)]
    f = 440 * 2 ** ((m - 69) / 12)
    n = int(step * 0.95 * SR)
    t = np.arange(n) / SR
    saw = 2 * ((f * t) % 1) - 1
    x = lp(saw, 700 + 900 * ((at - t0) / (t1 - t0))) * env(n, 0.003, step * 0.8)
    acc = 1.0 if k % 4 == 0 else 0.6
    put(st(x * acc, 0.15 * np.sin(k)), at, 0.16 + 0.08 * (at - t0) / (t1 - t0))
    k += 1
    at += step
# the hero (38-45): the whole machine at full power, rising to the cut
put(gears(7.0, 60, 0.5), 38.0)
put(servo(300, 1800, 7.0, 0.35), 38.0)
for b in range(int(7 * bpm / 60)):  # a hit on every beat, the machine pounding
    at = 38.0 + b * 60 / bpm
    put(thud(0.6 + 0.4 * b / 15, 52, 0.18), at)
    put(clank(0.18, 1.3, 0.12, (-1) ** b * 0.4, 90 + b), at + 60 / bpm / 2)
put(riser(3.0), 42.0, 0.2)

# ---------------------------------------------------------------- title and button
put(reverb(add(braam(1.8, 29.1, 6), thud(2.0, 34, 1.2)), 4.5, 0.45), 45.0, 0.32)
put(reverb(clank(0.6, 0.45, 2.0, 0, 99), 5, 0.6), 45.05, 0.3)  # a great ringing plate under the title
put(reverb(braam(0.8), 3, 0.3), 50.0, 0.35)
lock(52.6, 0.9, seed=111, big=True)
put(reverb(servo(900, 120, 1.6, 0.35), 3, 0.4), 52.8)  # spinning down

# ---------------------------------------------------------------- master
mix = out[:N]
i0, i1, r = int(24.6 * SR), int(25.0 * SR), int(0.03 * SR)
gate = np.ones(N)
gate[i0 : i0 + r] = np.linspace(1, 0, r)
gate[i0 + r : i1] = 0
mix = mix * gate[:, None]
mix = np.tanh(mix * 1.5) / 1.5
mix /= np.abs(mix).max() * 1.12
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("wrote", sys.argv[1], f"{len(mix) / SR:.2f}s")
