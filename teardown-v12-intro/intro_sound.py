"""Foley for the 12 s car intro: no engine, only the room and the machinery around it.

- a low dark room tone and a slow servo hum under the spotlight sweep;
- three banks of studio lights clunking on (2.26, 2.66, 3.06 s): a heavy contactor thunk, a ring of the hall and an
  electric buzz that settles;
- the split (4.0 s): a reversed swell sucked into a deep, slowed-down hit, a spray of metal latches letting go, and a
  low time-stretched drone under the bullet-time orbit, with a whoosh that circles the stereo field with the camera;
- the fly-off (6.9 s): whooshes as the bodywork is thrown clear; the landing on the engine (9.2 s): a soft sub drop.

    python3 intro_sound.py out.wav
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
rng = np.random.default_rng(2026)


def band(n, lo, hi):
    x = rng.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    y = np.fft.irfft(X, n)
    return y / (np.abs(y).max() + 1e-9)


def smooth(x):
    u = np.clip(x, 0, 1)
    return u * u * (3 - 2 * u)


L = np.zeros(N)
R = np.zeros(N)


def put(at, sig, g=1.0, pan=0.0):
    i = int(at * SR)
    j = min(N, i + len(sig))
    if i >= N:
        return
    L[i:j] += g * (1 - max(0, pan)) * sig[: j - i]
    R[i:j] += g * (1 + min(0, pan)) * sig[: j - i]


# room tone: a 41 Hz hum and a dark air bed, the lights' mains buzz joins once they are on
room = 0.05 * np.sin(2 * np.pi * 41 * t) + 0.04 * band(N, 40, 320)
lit = smooth((t - 2.26) / 0.1)
buzz = (0.012 * np.sin(2 * np.pi * 100 * t) + 0.006 * np.sin(2 * np.pi * 200 * t)) * lit * (0.6 + 0.4 * np.exp(-(t - 2.26).clip(0) / 0.8))
L += room + buzz
R += room + buzz

# the spotlight's servo while it sweeps (0-2.4 s): a soft motor whine gliding up a little
env = smooth(t / 0.4) * (1 - smooth((t - 1.9) / 0.4))
f = 310 + 40 * smooth(t / 2.2)
ph = 2 * np.pi * np.cumsum(f) / SR
servo = env * (0.035 * np.sin(ph) + 0.015 * np.sin(2 * ph + 0.4) + 0.01 * band(N, 900, 2400))
L += servo * 0.8
R += servo * 1.2


def thunk(seed):
    r = np.random.default_rng(seed)
    n = int(2.2 * SR)
    tt = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(55 + 70 * np.exp(-tt / 0.03)) / SR) * np.exp(-tt / 0.22)
    metal = sum(a * np.sin(2 * np.pi * fq * tt + r.uniform(0, 6)) * np.exp(-tt / d) for fq, a, d in ((180, 0.5, 0.25), (433, 0.25, 0.15), (1210, 0.08, 0.05)))
    click = r.standard_normal(n) * np.exp(-tt / 0.002) * 0.25
    hall = band(n, 120, 2500) * np.exp(-tt / 0.7) * 0.07  # the big room answering
    return body + metal + click + hall


for k, at in enumerate((2.26, 2.66, 3.06)):
    put(at, thunk(10 + k), 0.55 + 0.1 * k, pan=(-0.3, 0.0, 0.3)[k])


def click(seed):
    r = np.random.default_rng(seed)
    n = int(0.08 * SR)
    tt = np.arange(n) / SR
    return r.standard_normal(n) * np.exp(-tt / 0.003) * 0.6 + 0.5 * np.sin(2 * np.pi * 2300 * tt) * np.exp(-tt / 0.01)


# the split: a reversed swell into a slowed, deep hit
s0 = TL["split"][0]
n = int(1.2 * SR)
tt = np.arange(n) / SR
swell = band(n, 200, 6000) * (tt / 1.2) ** 3
put(s0 - 1.2, swell, 0.25)
n = int(3.5 * SR)
tt = np.arange(n) / SR
hit = np.sin(2 * np.pi * np.cumsum(38 + 60 * np.exp(-tt / 0.08)) / SR) * np.exp(-tt / 1.0)
hit += 0.25 * band(n, 60, 900) * np.exp(-tt / 0.5)
put(s0, hit, 0.7)
for k in range(9):  # the latches letting go, scattered over a fraction of a second
    put(s0 + 0.02 + 0.045 * k + 0.01 * np.sin(k * 2.3), click(30 + k), 0.18, pan=np.sin(k * 1.7) * 0.8)
# the bullet-time drone: two low tones gliding down, slow beating between them
o0, o1 = TL["orbit"]
env = smooth((t - o0) / 0.4) * (1 - smooth((t - o1 + 0.6) / 0.8))
f = 55 * 2 ** (-0.5 * smooth((t - o0) / (o1 - o0)))
drone = env * (0.08 * np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.05 * np.sin(2 * np.pi * np.cumsum(f * 1.503) / SR) + 0.03 * band(N, 80, 400))
L += drone
R += drone
# the orbit whoosh: band noise whose pan follows the camera round the car, loudest when it sweeps fastest
u = np.clip((t - o0) / (o1 - o0), 0, 1)
x = np.where(u < 0.5, 0.5 * (2 * u) ** 2.6, 1 - 0.5 * (2 * (1 - u)) ** 2.6)
ang = 2 * np.pi * x
speed = np.gradient(x) * SR
wh = band(N, 400, 3500) * np.clip(speed / speed.max(), 0, 1) ** 1.2 * 0.22
L += wh * (0.5 + 0.5 * np.sin(ang))
R += wh * (0.5 - 0.5 * np.sin(ang))
# the fly-off and the landing
f0, fd = TL["flyoff"]
for k in range(3):
    n = int(0.9 * SR)
    put(f0 + 0.15 * k, band(n, 500, 4000) * np.sin(np.pi * np.linspace(0, 1, n)) ** 2, 0.16, pan=(-0.6, 0.6, 0.0)[k])
n = int(3.0 * SR)
tt = np.arange(n) / SR
drop = np.sin(2 * np.pi * np.cumsum(30 + 30 * np.exp(-tt / 0.25)) / SR) * np.exp(-tt / 1.2) * (1 - np.exp(-tt / 0.02))
put(TL["orbit"][1], drop, 0.5)

st = np.stack([L, R], 1)
st *= np.minimum(1, t / 0.03)[:, None]
st /= np.abs(st).max() * 1.12
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "intro-fx.wav")
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print("wrote", out)
