"""Engine-only sound for the "all twelve together" insert: no music, no voice.

Each cylinder is its own pulse train: it fires once every two turns (720°), at its own crank angle (FIRE from kin.js),
on the real rpm curve from timeline.json. Only cylinders that have joined are summed, so the audience hears one
cylinder's thump (33 bangs a second at 4,000 rpm), then the note thicken as the others join in firing order, then
all twelve scream at 13,000 rpm (12 x 108.3 = 1,300 bangs a second). The sum goes through the same two exhaust
resonances as the Short's main sound (../teardown-v12-short/sound.py).

    python3 twelve_sound.py [out.wav]
"""

import json
import os
import sys
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TL = json.load(open(os.path.join(HERE, "timeline.json")))
SR = 48000
DUR = TL["duration"]
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(1991)

# kin.js: bank angle +-30, throw phases 0/120/240/240/120/0; rear cylinder of each mirrored pair fires a turn later
THROW = [0, 120, 240, 240, 120, 0]
FIRE = []
for i in range(12):
    bank = 30 if i < 6 else -30
    k = i % 6
    FIRE.append(((bank - THROW[k]) % 360) + (360 if k >= 3 else 0))
ORDER = [c + 1 for c in sorted(range(12), key=lambda i: FIRE[i])]
assert ORDER == [1, 9, 3, 8, 2, 7, 6, 10, 4, 11, 5, 12], ORDER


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


def bandnoise(n, lo, hi):
    x = rng.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    y = np.fft.irfft(X, n)
    return y / (np.abs(y).max() + 1e-9)


def weight(fq):
    hp = (fq / 70) ** 2 / (1 + (fq / 70) ** 2)
    lp = 1 / (1 + (fq / 3200) ** 2)
    res = 1 + 1.6 * np.exp(-(((fq - 950) / 320) ** 2)) + 0.9 * np.exp(-(((fq - 2300) / 600) ** 2))
    return hp * lp * res


rpm = rpm_curve(t)
theta = 360.0 * np.cumsum(rpm / 60.0) / SR  # real crank angle in degrees
degps = rpm * 6.0  # degrees a second
load = np.clip((rpm - 3000) / 10000, 0, 1)

# join times, as in main.js: cylinder 1 from the start, the others in firing order joinGap apart, smoother over joinRamp
join = [None] * 12
for j, c in enumerate(ORDER):
    join[c - 1] = -1.0 if j == 0 else TL["joinStart"] + (j - 1) * TL["joinGap"]


def active(i):
    if join[i] < 0:
        return np.ones(N)
    return smoother((t - join[i]) / TL["joinRamp"])


# ------------------------------------------------------------ one pulse train per cylinder
tau = 0.0042 * np.sqrt(4000.0 / np.maximum(rpm, 500))  # each bang rings shorter as the revs rise
body_tau = 0.011 * np.sqrt(4000.0 / np.maximum(rpm, 500))
bangs = np.zeros(N)
left = np.zeros(N)
right = np.zeros(N)
for i in range(12):
    cr = np.random.default_rng(100 + i)
    phase = np.mod(theta - FIRE[i], 720.0)  # degrees since this cylinder last fired
    since = phase / np.maximum(degps, 1.0)  # seconds since it fired
    f_res = 950 * cr.uniform(0.95, 1.05)
    amp = cr.uniform(0.88, 1.0)
    crack = np.exp(-since / tau) * np.sin(2 * np.pi * f_res * since)  # the exhaust pulse ringing in its pipe
    thump = np.exp(-since / body_tau) * np.sin(2 * np.pi * 160 * since)  # the low body of the bang
    grit = bandnoise(N, 400, 5000) * np.exp(-since / (tau * 0.8))
    p = amp * active(i) * (0.9 * crack + 0.8 * thump + 0.25 * grit)
    bangs += p
    if i < 6:
        left += p
    else:
        right += p

# the two exhaust resonances on the whole sum (FFT EQ)
def shape(x):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X * weight(np.maximum(f, 1.0)), len(x))


n_active = sum(active(i) for i in range(12))
roar = bandnoise(N, 180, 2600) * (0.03 + 0.3 * load**1.5) * (n_active / 12)
ph_rev = 2 * np.pi * np.cumsum(rpm / 60.0) / SR
whine = 0.02 * (0.4 + load) * np.sin(37 * ph_rev)

mid = shape(bangs)
L = 0.7 * mid + 0.3 * shape(left) + roar + whine
R = 0.7 * mid + 0.3 * shape(right) + roar + whine
st = np.stack([L, R], 1)
st = np.tanh(st / (np.abs(st).max() + 1e-9) * 1.6) / np.tanh(1.6)
fade = np.minimum(1, np.minimum(t / 0.01, (DUR - t) / 0.1))  # only a 0.1 s fade at the end
st *= fade[:, None]
st /= np.abs(st).max() * 1.12
out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/claude-0/s/199483887476/scratchpad/td/teardown-out/twelve-raw.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print("wrote", out, f"{DUR}s", "order", ORDER)
