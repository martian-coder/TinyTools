"""Engine-only soundtrack for the V12 Short: no music, no voice. Everything is synthesised from timeline.json, so it
cannot drift from the picture.

- Firing: a 12-cylinder four-stroke fires 6 times a revolution, so the fundamental is rpm / 60 * 6 Hz (400 Hz at
  4,000 rpm, 1,300 Hz at 13,000). Harmonics are weighted by two exhaust resonances; half and whole engine orders add
  the rasp of uneven pulses.
- Intake roar: band-passed noise that swells with rpm and pulses with each firing.
- Gear-train whine (the RA121E's cams are gear driven): a quiet order-37 tone.
- Valve tick, metal clunks when each assembly comes off or goes back, a short scrape when the section plane lands.

    python3 sound.py [out.wav]
"""

import json
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TL = json.load(open(os.environ.get("TIMELINE", os.path.join(HERE, "timeline.json"))))
SR = 48000
DUR = TL["duration"]
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(1991)


def smoother(x):
    u = np.clip(x, 0, 1)
    return u * u * u * (u * (u * 6 - 15) + 10)


def rpm_curve(tt):
    K = TL["rpm"]
    out = np.full_like(tt, K[-1][1], dtype=float)
    out[tt <= K[0][0]] = K[0][1]
    for (t0, r0), (t1, r1) in zip(K, K[1:]):
        m = (tt > t0) & (tt <= t1)
        out[m] = r0 + (r1 - r0) * smoother((tt[m] - t0) / (t1 - t0))
    return out


def onepole_lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x)
    acc = 0.0
    # chunked IIR via scipy-free recursion: vectorise with a cumulative trick is unstable, so loop in blocks
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def bandnoise(n, lo, hi):
    """noise band-limited by an FFT mask (fast, no recursion)"""
    x = rng.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    y = np.fft.irfft(X, n)
    return y / (np.abs(y).max() + 1e-9)


rpm = rpm_curve(t)
f_rev = rpm / 60.0
f_fire = f_rev * 6
ph_fire = 2 * np.pi * np.cumsum(f_fire) / SR
ph_rev = 2 * np.pi * np.cumsum(f_rev) / SR
load = np.clip((rpm - 3000) / 10000, 0, 1)

# ------------------------------------------------------------ firing harmonics through exhaust resonances
def weight(fq):
    hp = (fq / 70) ** 2 / (1 + (fq / 70) ** 2)
    lp = 1 / (1 + (fq / 3200) ** 2)
    res = 1 + 1.6 * np.exp(-(((fq - 950) / 320) ** 2)) + 0.9 * np.exp(-(((fq - 2300) / 600) ** 2))
    return hp * lp * res


eng = np.zeros(N)
for h in range(1, 36):
    fq = f_fire * h
    a = weight(fq) / h**0.75 * (fq < 18000)
    eng += a * np.sin(h * ph_fire + 0.7 * h)
# half and whole engine orders: the uneven bits that make it sound like twelve cylinders, not a siren
for order, amp in ((0.5, 0.18), (1.0, 0.22), (1.5, 0.12), (3.0, 0.3), (4.5, 0.1)):
    fq = f_rev * order
    eng += amp * weight(np.maximum(fq, 1)) * np.sin(order * ph_rev + order)
for order, amp in ((7.5, 0.08), (9.0, 0.1), (10.5, 0.07)):
    eng += amp * weight(f_rev * order) * np.sin(order * ph_rev)
eng *= 0.55 + 0.75 * load  # opens up with the throttle

# combustion grit: noise gated by each firing, so the bark has texture
pulse = np.clip(np.cos(ph_fire), 0, 1) ** 6
grit = bandnoise(N, 300, 4200) * pulse * (0.08 + 0.22 * load)

# ------------------------------------------------------------ intake roar, gear whine, valve tick
roar = bandnoise(N, 180, 2600) * (0.05 + 0.4 * load**1.5) * (0.7 + 0.3 * np.cos(ph_fire))
whine = 0.035 * (0.4 + load) * np.sin(37 * ph_rev) + 0.02 * (0.3 + load) * np.sin(74 * ph_rev + 1.0)
ph_valve = 12 * ph_rev  # 48 valves, a tick per lift, felt as a 12th order buzz
tick = bandnoise(N, 3000, 8000) * np.clip(np.cos(ph_valve), 0, 1) ** 40 * 0.06 * (1 - 0.6 * load)

engine = eng + grit + roar + whine + tick
if "catch" in TL:
    # before it catches there is no combustion: only the starter and the air squeezed in each cylinder
    lit = smoother((t - TL["catch"]) / 0.12)
    crank_on = (rpm > 1).astype(float)
    chuff = bandnoise(N, 120, 1400) * np.clip(np.cos(ph_fire), 0, 1) ** 3 * 0.35 * crank_on
    s0, s1 = TL["starter"]
    st_env = smoother((t - s0) / 0.25) * (1 - smoother((t - s1) / 0.4))
    f_st = 900 + 500 * smoother((t - s0) / 0.6)  # the starter motor winding up
    starter = st_env * (0.22 * np.sin(2 * np.pi * np.cumsum(f_st) / SR) + 0.12 * np.sin(2 * np.pi * np.cumsum(f_st * 2.01) / SR) + 0.08 * bandnoise(N, 2000, 6000))
    engine = engine * lit + (chuff + starter) * (1 - lit) + 0.4 * starter * lit
engine = np.tanh(engine * 1.4) / 1.4  # a little saturation, like a mic close to a hot engine
if "engineOn" in TL:
    # the engine is heard only while the film shows it running: windows [fade-in start, full, fade-out start, silent]
    gate = np.zeros(N)
    for w in TL["engineOn"]:
        a0, a1, b0, b1 = w if len(w) == 4 else (w[0], w[0], w[1], w[2])
        up = np.ones(N) if a1 <= a0 else smoother((t - a0) / (a1 - a0))
        down = np.ones(N) if b1 <= b0 else 1 - smoother((t - b0) / (b1 - b0))
        gate = np.maximum(gate, up * down * (t >= a0) * (t <= max(b1, b0)))
    engine = engine * gate


# ------------------------------------------------------------ mechanical one-shots
def clunk(dur=0.9, pitch=1.0, seed=0):
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    tt = np.arange(n) / SR
    y = np.zeros(n)
    # an inharmonic metal body: bolted magnesium and steel
    for f, a, d in ((96, 1.0, 0.25), (231, 0.6, 0.18), (417, 0.45, 0.12), (763, 0.3, 0.08), (1311, 0.2, 0.05), (2240, 0.12, 0.03)):
        y += a * np.sin(2 * np.pi * f * pitch * tt + r.uniform(0, 6)) * np.exp(-tt / d)
    click = r.standard_normal(n) * np.exp(-tt / 0.004)
    return 0.8 * y + 0.5 * click


def whoosh(dur=0.9, seed=0):
    n = int(dur * SR)
    x = bandnoise(n, 400, 3000)
    env = np.sin(np.pi * np.linspace(0, 1, n)) ** 2
    return x * env


def ratchet(clicks=7, rate=11.0, seed=0):
    """a socket wrench: sharp little pawl clicks, each a short ring of steel"""
    r = np.random.default_rng(seed)
    n = int((clicks / rate + 0.2) * SR)
    y = np.zeros(n)
    m = int(0.05 * SR)
    tt = np.arange(m) / SR
    for k in range(clicks):
        c = r.standard_normal(m) * np.exp(-tt / 0.003) * 0.6
        for f, a in ((2900, 0.5), (4700, 0.35), (6900, 0.2)):
            c += a * np.sin(2 * np.pi * f * r.uniform(0.97, 1.03) * tt) * np.exp(-tt / 0.012)
        i = int((k / rate + r.uniform(-0.004, 0.004)) * SR)
        y[max(0, i) : max(0, i) + m] += c[: len(y[max(0, i) : max(0, i) + m])] * (0.8 + 0.2 * r.uniform())
    return y


def scrape(dur=1.3):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    x = bandnoise(n, 1500, 7000) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * tt))
    return x * np.sin(np.pi * np.linspace(0, 1, n)) ** 1.5


fx = np.zeros(N)


def put(at, sig, gain):
    i = int(at * SR)
    j = min(N, i + len(sig))
    if i < N:
        fx[i:j] += gain * sig[: j - i]


pd = TL.get("partDur", 1.0)
for k, (name, at) in enumerate(TL.get("explode", {}).items()):
    put(at - 0.75, ratchet(6, 12.0, 60 + k), 0.16)  # the bolts come out first
    put(at - 0.05, whoosh(0.7, k), 0.18)
    put(at + pd * 0.55, clunk(0.9, 1.0 + 0.06 * k, k), 0.5)  # lands at the end of its overshoot
for k, (name, at) in enumerate(TL.get("assemble", {}).items()):
    put(at - 0.05, whoosh(0.6, 10 + k), 0.14)
    put(at + pd * 0.8, clunk(0.8, 0.92 + 0.05 * k, 20 + k), 0.6)  # seated
    put(at + pd * 0.8 + 0.25, ratchet(4, 14.0, 80 + k), 0.12)  # and bolted down
if "boost" in TL:
  b0, b1, b2, b3 = TL["boost"]
  put(b0, whoosh(b1 - b0 + 0.4, 40), 0.2)  # heads, covers and intake lift away for the bores shot
  put(b2, whoosh(b3 - b2 + 0.4, 41), 0.18)
if "explode" in TL:
  put(11.84, clunk(1.2, 0.7, 50), 0.35)  # the hard cut to the front view lands on a low hit
if "cut" in TL:
  put(TL["cut"][0], scrape(TL["cut"][1] - TL["cut"][0] + 0.3), 0.22)
  put(TL["uncut"][0], scrape(TL["uncut"][1] - TL["uncut"][0] + 0.3), 0.18)

# ------------------------------------------------------------ mix, stereo, fades, write
mono = 0.85 * engine + fx
fade = np.minimum(1, np.minimum(t / 0.05, (DUR - t) / float(os.environ.get('FADE_OUT', 1.5))))
mono *= fade
d = int(0.011 * SR)  # a short Haas offset for width
L = mono + 0.25 * np.concatenate([np.zeros(d), engine[:-d]]) * fade
R = mono + 0.25 * np.concatenate([engine[d:], np.zeros(d)]) * fade
st = np.stack([L, R], 1)
peak = np.abs(st).max() * 1.12
st /= peak
if os.environ.get("STEMS"):
    # the engine and the foley apart, on the same scale as the mix, so the score can duck under the engine only
    np.save(os.environ["STEMS"] + "-engine.npy", (0.85 * engine * fade / peak).astype(np.float32))
    np.save(os.environ["STEMS"] + "-fx.npy", (fx * fade / peak).astype(np.float32))
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "engine.wav")
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print("wrote", out, f"{DUR}s")
