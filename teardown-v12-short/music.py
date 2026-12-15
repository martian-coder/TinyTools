"""Dramatic score for the whole 2:34 Short, synthesised (no samples, no licences). D minor, 96 bpm.

Low string pad and a sixteenth-note ostinato that build with an intensity curve, taiko-style drums, risers into the
big moments and braam + boom impacts on them. Times are on the FINAL cut: main film 0-88 s, the single-cylinder
spin-up 88-112, the all-twelve scene 112-132, the main film's last 22 s 132-154.

    python3 music.py out.wav
"""

import sys
import wave

import numpy as np

SR = 48000
DUR = 154.0
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(7)
BPM = 96
BEAT = 60 / BPM
BAR = 4 * BEAT


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def smooth(x):
    u = np.clip(x, 0, 1)
    return u * u * (3 - 2 * u)


def curve(keys, tt):
    k = np.array(keys, float)
    return np.interp(tt, k[:, 0], k[:, 1])


def lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR)
    y = np.empty_like(x)
    z = 0.0
    for i in range(len(x)):  # short signals only (notes); long ones go through fft_lp
        z = (1 - a) * x[i] + a * z
        y[i] = z
    return y


def fft_lp(x, fc, order=2):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / (1 + (f / fc) ** (2 * order)), len(x))


def saw(f, n, ph=0.0, harm=14):
    tt = np.arange(n) / SR
    y = np.zeros(n)
    for h in range(1, harm + 1):
        y += np.sin(2 * np.pi * f * h * tt + ph * h) / h * (f * h < 12000)
    return y


def put(buf, at, sig, g=1.0):
    i = int(at * SR)
    if i >= len(buf) or i + len(sig) <= 0:
        return
    s0 = max(0, -i)
    j = min(len(buf), i + len(sig))
    buf[max(i, 0):j] += g * sig[s0 : s0 + j - max(i, 0)]


# ------------------------------------------------------------ the shape of the film
# intensity 0..1 drives every layer; marks are on the final cut
INT = [(0, 0.55), (4.4, 0.3), (12, 0.4), (20.0, 0.5), (20.6, 0.8), (29.4, 0.6), (40, 0.62), (60, 0.68), (67.5, 0.72),
       (74.8, 0.85), (75.2, 1.0), (87.6, 1.0), (88.2, 0.2), (93.2, 0.3), (93.6, 0.6), (98.0, 0.65), (104.4, 1.0),
       (108.0, 0.85), (111.8, 0.6), (112.2, 0.45), (122.8, 0.6), (127.0, 1.0), (131.6, 0.85), (132.2, 0.55),
       (138.4, 0.7), (143.0, 1.0), (147.6, 0.9), (148.4, 0.45), (154, 0.0)]
inten = curve(INT, t)
IMPACTS = [(0.05, 0.6), (4.8, 0.7), (11.84, 0.5), (20.4, 1.0), (75.0, 1.0), (88.0, 0.7), (93.45, 0.8), (104.5, 1.0),
           (112.0, 0.6), (127.0, 1.0), (143.0, 1.0), (148.0, 1.0)]
RISERS = [(17.6, 20.4), (71.0, 75.0), (98.2, 104.5), (123.0, 127.0), (138.5, 143.0)]

# chords, two bars each: Dm  Bb  F  C  (i VI III VII), as MIDI roots plus voicings
PROG = [(50, [62, 65, 69]), (46, [62, 65, 70]), (53, [60, 65, 69]), (48, [60, 64, 67])]

L = np.zeros(N)
R = np.zeros(N)

# ------------------------------------------------------------ string pad: detuned saws, slow filter with intensity
pad_l = np.zeros(N)
pad_r = np.zeros(N)
nbars = int(DUR / BAR) + 2
for b in range(0, nbars, 2):
    root, voc = PROG[(b // 2) % len(PROG)]
    at = b * BAR
    n = int(2 * BAR * SR) + int(0.6 * SR)
    env = np.minimum(1, np.arange(n) / (0.5 * SR)) * np.minimum(1, (n - np.arange(n)) / (0.6 * SR))
    for k, m in enumerate([root - 12, root] + voc):
        f = hz(m)
        sl = saw(f * 1.003, n, 0.3 * k, 10)
        sr = saw(f * 0.997, n, 1.1 * k, 10)
        put(pad_l, at, sl * env, 0.07)
        put(pad_r, at, sr * env, 0.07)
pad_dark_l, pad_dark_r = fft_lp(pad_l, 450), fft_lp(pad_r, 450)
pad_bri_l, pad_bri_r = fft_lp(pad_l, 2400), fft_lp(pad_r, 2400)
g = 0.35 + 0.65 * inten
L += g * ((1 - inten) * pad_dark_l + inten * pad_bri_l)
R += g * ((1 - inten) * pad_dark_r + inten * pad_bri_r)

# ------------------------------------------------------------ ostinato: sixteenth notes, root / octave / fifth pattern
ost = np.zeros(N)
PAT = [0, 12, 0, 7, 0, 12, 0, 10, 0, 12, 0, 7, 12, 10, 7, 3]
sixteenth = BEAT / 4
note_n = int(0.16 * SR)
decay = np.exp(-np.arange(note_n) / (0.05 * SR))
cache = {}
for i in range(int(DUR / sixteenth)):
    at = i * sixteenth
    lvl = np.interp(at, t[:: SR // 100], inten[:: SR // 100])
    if lvl < 0.42:
        continue
    b = int(at / BAR)
    root, _ = PROG[(b // 2) % len(PROG)]
    m = root - 12 + PAT[i % 16]
    if m not in cache:
        cache[m] = lp(saw(hz(m), note_n, 0, 8) * decay, 1400)
    acc = 1.0 if i % 4 == 0 else 0.7
    put(ost, at, cache[m], 0.22 * acc * smooth((lvl - 0.42) / 0.2))
L += ost
R += ost


# ------------------------------------------------------------ drums
def taiko(vel=1.0, f0=95, f1=48):
    n = int(0.9 * SR)
    tt = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-tt / 0.05)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.32)
    skin = rng.standard_normal(n) * np.exp(-tt / 0.02)
    return vel * (0.9 * body + 0.18 * fft_lp(skin, 1800))


def rim(vel=1.0):
    n = int(0.25 * SR)
    tt = np.arange(n) / SR
    x = rng.standard_normal(n) * np.exp(-tt / 0.035)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X *= np.exp(-(((f - 2200) / 900) ** 2))
    return vel * np.fft.irfft(X, n) * 6


T_BIG, T_LOW, T_RIM = taiko(1.0), taiko(0.8, 120, 62), rim()
drums = np.zeros(N)
for b in range(int(DUR / BAR) + 1):
    at = b * BAR
    lvl = np.interp(at, t[:: SR // 100], inten[:: SR // 100])
    if lvl < 0.55:
        continue
    w = smooth((lvl - 0.55) / 0.25)
    for bt, s, v in ((0, T_BIG, 1.0), (1.5, T_LOW, 0.7), (2.0, T_BIG, 0.85), (3.5, T_LOW, 0.6)):
        put(drums, at + bt * BEAT, s, 0.5 * v * w)
    if lvl > 0.8:
        for bt in (1, 3):
            put(drums, at + bt * BEAT, T_RIM, 0.12 * w)
        if b % 4 == 3:  # a fill into every fourth bar
            for k in range(4):
                put(drums, at + 3 * BEAT + k * BEAT / 4, T_LOW, 0.35 + 0.1 * k)
L += drums
R += drums


# ------------------------------------------------------------ risers and impacts
def riser(dur):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    u = tt / dur
    x = rng.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    X *= 1 / (1 + (f / 6000) ** 2) * (f > 300)
    noise = np.fft.irfft(X, n)
    noise /= np.abs(noise).max() + 1e-9
    tone = np.sin(2 * np.pi * np.cumsum(hz(50) * 2 ** (2 * u)) / SR) + 0.5 * np.sin(2 * np.pi * np.cumsum(hz(62) * 2 ** (2 * u)) / SR)
    return (0.25 * noise * u**2 + 0.22 * tone * u**1.5) * np.minimum(1, (n - np.arange(n)) / (0.02 * SR))


def impact(vel=1.0):
    n = int(4.5 * SR)
    tt = np.arange(n) / SR
    boom = np.sin(2 * np.pi * np.cumsum(32 + 40 * np.exp(-tt / 0.12)) / SR) * np.exp(-tt / 1.1)
    br = np.zeros(n)
    for m in (26, 38, 45, 50):  # a braam: D1, D2, A2, D3 saws, filter swelling open then closing
        br += saw(hz(m), n, 0.0, 16)
    sweep = np.exp(-tt / 1.6) * (1 - np.exp(-tt / 0.04))
    br = fft_lp(br, 900) * sweep * 0.35
    crash = rng.standard_normal(n) * np.exp(-tt / 0.6) * 0.08
    crash = crash - fft_lp(crash, 2500)
    return vel * (1.0 * boom + br + crash)


fx = np.zeros(N)
for a, b in RISERS:
    put(fx, a, riser(b - a), 0.8)
IMP = impact(1.0)
for at, v in IMPACTS:
    put(fx, at, IMP, 0.75 * v)
L += fx
R += fx


# ------------------------------------------------------------ space: a short noise reverb, then master
def reverb(x, secs=1.9, mix=0.22):
    n = int(secs * SR)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / (secs / 6.9 * SR))
    ir = fft_lp(ir, 5000)
    ir /= np.sqrt((ir**2).sum())
    m = len(x) + n
    y = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[: len(x)]
    return (1 - mix) * x + mix * y * 3


L, R = reverb(L), reverb(R)
fade = np.minimum(1, np.minimum(t / 0.02, (DUR - t) / 3.0))
st = np.stack([L * fade, R * fade], 1)
st = np.tanh(st / np.abs(st).max() * 1.3) / np.tanh(1.3)
st /= np.abs(st).max() * 1.12
out = sys.argv[1]
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print("wrote", out)
