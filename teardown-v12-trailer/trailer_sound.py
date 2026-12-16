"""The teaser's soundtrack, 55 s: real Formula 1 engines (field recordings by Edvvc, Wikimedia Commons, CC BY-SA 3.0,
mostly Goodwood Festival of Speed) cut to the picture, over synthesised trailer design: a sub drone, braam hits on
the title cards, a riser, a heartbeat, a suck-back into silence and the drop.

usage: F1A=<dir with wav/> python3 trailer_sound.py out.wav
"""

import os
import sys
import wave

import numpy as np

SR = 48000
DUR = 55.0
N = int(DUR * SR)
F1A = os.environ.get("F1A", "/tmp/claude-0/s/199483887476/scratchpad/f1audio")
rng = np.random.default_rng(11)


def load(name, a=0.0, b=None):
    with wave.open(os.path.join(F1A, "wav", name + ".wav")) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()).astype(float) / 32768
    if x.shape[1] == 1:
        x = np.repeat(x, 2, 1)
    x = x[int(a * SR) : None if b is None else int(b * SR)]
    return x / (np.sqrt((x**2).mean()) + 1e-9) * 0.1  # every source to the same RMS; the mix sets levels


def fade(x, fi=0.02, fo=0.05):
    x = x.copy()
    n = len(x)
    i, o = min(int(fi * SR), n // 2), min(int(fo * SR), n // 2)
    if i:
        x[:i] *= np.linspace(0, 1, i)[:, None]
    if o:
        x[-o:] *= np.linspace(1, 0, o)[:, None]
    return x


def speed(x, r):
    """resample: r < 1 slows and lowers (tape-style)"""
    n = int(len(x) / r)
    src = np.arange(n) * r
    return np.stack([np.interp(src, np.arange(len(x)), x[:, c]) for c in range(2)], 1)


def lp_fft(x, fc, hp=0.0):
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = 1 / np.sqrt(1 + (f / fc) ** 4)
    if hp:
        g *= 1 / np.sqrt(1 + (hp / np.maximum(f, 1e-3)) ** 4)
    return np.fft.irfft(X * (g[:, None] if X.ndim == 2 else g), n=len(x), axis=0)


def reverb(x, secs=2.5, mix=0.3):
    n = int(secs * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal((n, 2)) * np.exp(-6.9 * t / secs)[:, None]
    ir = lp_fft(ir, 5000)
    ir /= np.sqrt((ir**2).sum(0))
    L = len(x) + n
    nfft = 1 << (L - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, nfft, axis=0) * np.fft.rfft(ir, nfft, axis=0), nfft, axis=0)[: len(x)]
    return x * (1 - mix) + y * mix * 3


out = np.zeros((N + 6 * SR, 2))


def put(x, at, g=1.0):
    i = int(at * SR)
    out[i : i + len(x)] += g * x[: len(out) - i]


def env(n, a, d):
    t = np.arange(n) / SR
    return (1 - np.exp(-t / max(a, 1e-4))) * np.exp(-t / d)


def boom(g=1.0, f0=52, secs=4.0):
    """a trailer hit: a falling sine thump, a noise crack and a dark braam"""
    n = int(secs * SR)
    t = np.arange(n) / SR
    f = f0 * (1 + 1.6 * np.exp(-t / 0.06))
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.003, 1.1)
    crack = lp_fft(rng.standard_normal(n), 3000) * env(n, 0.001, 0.08) * 0.6
    br = sum(np.sign(np.sin(2 * np.pi * (f0 * m) * t + p)) for m, p in ((1, 0), (1.5, 1), (2.003, 2), (2.997, 3))) * 0.12
    br = lp_fft(br, 380) * env(n, 0.04, 1.3)
    x = (sub + crack + br)[:, None] * np.array([[1.0, 1.0]])
    return g * x


def riser(secs, g=1.0):
    n = int(secs * SR)
    t = np.arange(n) / SR
    k = t / secs
    noise = rng.standard_normal((n, 2))
    # a noise sweep opening up, with a pitch climbing under it
    sw = np.stack([lp_fft(noise[:, c] * k**2, 600 + 7000 * k[-1]) for c in range(2)], 1)
    tone = np.sin(2 * np.pi * np.cumsum(110 * 2 ** (3 * k**1.5)) / SR) * k**2.5 * 0.5
    return g * (sw * k[:, None] ** 1.5 * 0.5 + tone[:, None])


def heartbeat(at, n_beats, bpm=62, g=1.0):
    for b in range(n_beats):
        for dt, v in ((0, 1.0), (0.24, 0.65)):
            n = int(0.5 * SR)
            t = np.arange(n) / SR
            x = np.sin(2 * np.pi * 48 * t) * env(n, 0.004, 0.09) * v
            put(x[:, None] * np.ones((1, 2)), at + b * 60 / bpm + dt, g)


# ---------------------------------------------------------------- design bed
# a low drone the whole way through the build, gone at the drop
n = int(25.0 * SR)
t = np.arange(n) / SR
drone = (np.sin(2 * np.pi * 36.7 * t) * 0.5 + np.sin(2 * np.pi * 55.0 * t + 1) * 0.3)[:, None] * np.ones((1, 2))
drone += lp_fft(rng.standard_normal((n, 2)), 220) * 0.6
drone *= (np.clip(t / 2.0, 0, 1) * (0.55 + 0.45 * np.clip((t - 10) / 14, 0, 1)) * (1 - 0.65 * np.clip((t - 22.0) / 0.3, 0, 1)) * (1 - np.clip((t - 24.4) / 0.2, 0, 1)))[:, None]
put(drone, 0, 0.16)

# card hits
for at, g in ((0.15, 0.5), (8.2, 0.9), (14.6, 0.95), (20.6, 1.0)):
    put(boom(g), at, 0.3)

# ---------------------------------------------------------------- the build: the engines heard from far away
# shot 2: the car in the dark, a V8 idling somewhere in the building (low-passed, distant)
idle = lp_fft(load("Red_Bull-Renault_RB5_(2009)", 1.0, 8.0), 900)
put(fade(reverb(idle, 2.0, 0.5), 0.8, 1.2), 3.0, 0.35)
# shot 4: the trumpets, a V12 breathing at low revs
bed12 = lp_fft(load("Superleague_Formula_V12_Brands_Hatch_2010", 4.0, 9.0), 1400)
put(fade(reverb(bed12, 2.0, 0.4), 0.6, 0.8), 10.0, 0.4)
# shot 6: time frozen, the Ferrari V12 scream reversed and slowed to a groan
frz = speed(load("Ferrari_312_68_(1968)", 2.0, 4.6)[::-1], 0.35)
put(fade(reverb(lp_fft(frz, 2500), 3.0, 0.5), 0.5, 0.8)[: int(4.4 * SR)], 16.2, 0.28)
# the riser into the drop, a heartbeat under the single cylinder, then the suck-back
put(riser(2.0), 20.6, 0.1)
heartbeat(22.25, 3, bpm=78, g=0.55)
# shot 8: the one slow bang (a V12 crack slowed 4x, deep and long)
bang = speed(load("Ferrari_312_68_(1968)", 3.30, 3.62), 0.25)
put(fade(reverb(bang, 3.0, 0.45), 0.005, 0.5), 23.45, 0.4)

# ---------------------------------------------------------------- the drop: real F1 engines on every cut
MONTAGE = [
    # (at, until, file, from-seconds in the recording, gain)
    (25.0, 26.3, "Ferrari_312_68_(1968)", 2.6, 1.0),
    (26.3, 27.4, "Red-Bull-Cosworth-STR1-2006-David-Coulthard", 18.3, 1.0),
    (27.4, 28.6, "Red_Bull-Cosworth_RB1_(2005)", 17.6, 1.0),
    (28.6, 29.6, "Alfa_Romeo_182_(1982)", 14.0, 1.0),
    (29.6, 31.0, "McLaren-Mercedes_MP4_23_(2008)", 3.8, 0.95),
    (31.0, 32.4, "Ferrari_312_68_(1968)", 2.2, 1.0),
    (32.4, 33.6, "Williams-Renault_FW18_(1996)", 4.4, 1.0),
    (33.6, 35.0, "Red-Bull-Cosworth-STR1-2006-David-Coulthard", 18.0, 1.0),
    (35.0, 36.3, "Ferrari_312_B3S_Spazzaneve_(1972)", 3.6, 1.0),
    (36.3, 38.0, "F1-start-echoing-in-the-grounds-of-Goodwood-House", 7.6, 1.0),
]
for at, until, f, a, g in MONTAGE:
    x = load(f, a, a + (until - at) + 0.12)
    put(fade(x, 0.012, 0.1), at, 2.3 * g)
# a hit on every cut, the biggest on the drop and on the slam back together
def crack(g=1.0):
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    x = lp_fft(rng.standard_normal((n, 2)), 9000, hp=900) * env(n, 0.0008, 0.07)[:, None]
    return g * x


for k, (at, *_) in enumerate(MONTAGE):
    put(boom(0.5, 48, 1.5), at, 0.35 if k != 1 else 0.6)
    put(crack(), at, 0.5 if k != 1 else 0.8)  # a broadband edge, so the hit survives a phone speaker
put(boom(1.2, 44, 5.0), 25.0, 0.5)
put(boom(1.0, 46, 3.0), 36.3, 0.55)

# ---------------------------------------------------------------- the hero: a sustained V12 at the limiter
hero = []
for k in range(5):
    seg = load("Ferrari_312_68_(1968)", 2.4, 4.2)
    hero.append(seg)
xf = int(0.25 * SR)
h = hero[0]
for s in hero[1:]:
    w = np.linspace(0, 1, xf)[:, None]
    h = np.concatenate([h[:-xf], h[-xf:] * (1 - w) + s[:xf] * w, s[xf:]])
h = h[: int(7.0 * SR)]
bed = load("Alfa_Romeo_182_(1982)", 1.0, 8.0)[: len(h)]
hero_mix = 0.75 * h + 0.45 * bed
hero_mix *= np.linspace(0.85, 1.15, len(hero_mix))[:, None]  # climbing to the cut
put(fade(hero_mix, 0.05, 0.02), 38.0, 3.6)
put(riser(3.0), 42.0, 0.18)

# ---------------------------------------------------------------- the title and the button
put(reverb(boom(1.4, 40, 6.0), 4.0, 0.45), 45.0, 0.3)
n = int(9.5 * SR)
t = np.arange(n) / SR
tail = lp_fft(rng.standard_normal((n, 2)), 160) * np.exp(-t / 3.5)[:, None] * 0.6
put(tail, 45.0, 0.25)
put(boom(0.7), 50.0, 0.45)
blip = load("McLaren-Mercedes_MP4_23_(2008)", 3.4, 5.0)
put(fade(reverb(blip, 2.5, 0.35), 0.02, 0.6), 52.4, 1.4)

# ---------------------------------------------------------------- master
mix = out[:N]
# the beat before the drop is dead silence
i0, i1, r = int(24.6 * SR), int(25.0 * SR), int(0.03 * SR)
gate = np.ones(N)
gate[i0 : i0 + r] = np.linspace(1, 0, r)
gate[i0 + r : i1] = 0
mix = mix * gate[:, None]
mix = np.tanh(mix * 1.6) / 1.6  # glue the hits and engines together
mix /= np.abs(mix).max() * 1.12
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("wrote", sys.argv[1], f"{len(mix) / SR:.2f}s")
