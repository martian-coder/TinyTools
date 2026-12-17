"""The teaser's soundtrack, take 5: the robot groove, with our own F1 engine sound and a commentary remix.

Music: an original, feel-good 116 bpm groove (funky synth bass, hand claps, syncopated chord stabs, a hook on the hero
shot), with snaps and whooshes locked to every cut. F1 sound: our own V12, synthesised from its firing pulses
(no recordings), kept subtle: Doppler pass-bys on the car shots, a grid start, a launch into the drop, a low V12 bed
under the piston shots, a slow-motion pass in bullet time. Commentary: original lines spoken by synthetic
voices (commentary.py), finished in era styles (tape, 90s broadcast, modern) and chopped like a remix, low in the mix.

usage: python3 groove_score.py out.wav      (env COMM=<commentary wav dir>)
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



# ---------------------------------------------------------------- the epic kit (brass, timpani, spiccato, choir,
# breakbeat, synth bass, glitches): all rounded off at the top, so it hits hard without hurting
def brass(notes, dur, g=1.0, att=0.08, rel=0.5, bright=3200, swell=False, spread=0.5):
    """a horn and trombone section: detuned saws through a filter that opens with the breath, so it 'blats' warmly"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    raw = np.zeros((n, 2))
    for k, mm in enumerate(notes):
        f0 = hz(mm)
        for v, det in enumerate((-6, 0, 7)):
            f = f0 * 2 ** (det / 1200) * (1 + 0.002 * np.sin(2 * np.pi * 5.2 * t + v))
            ph = np.cumsum(f) / SR + rng.uniform(0, 1)
            raw += st(2 * (ph % 1) - 1, spread * (v - 1) * (1 if k % 2 else -1)) * 0.25
    e = adsr(n, att if not swell else dur * 0.8, rel)
    dark = lp(raw, 420, hp=50)
    brt = lp(raw, bright, hp=80)
    o = dark + (brt - dark) * (e**1.4)[:, None]
    return o * e[:, None] * g / max(1, len(notes)) ** 0.5


def timpani(mm, g=1.0, dec=1.6):
    n = int(dec * 2.5 * SR)
    t = np.arange(n) / SR
    f = hz(mm) * (1 + 0.04 * np.exp(-t / 0.08))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = (np.sin(ph) + 0.5 * np.sin(1.5 * ph) * np.exp(-t / 0.6) + 0.3 * np.sin(1.99 * ph) * np.exp(-t / 0.4)) * np.exp(-t / dec)
    x += lp(rng.standard_normal(n), 500) * np.exp(-t / 0.05) * 1.2
    return st(lp(x * np.minimum(1, t / 0.003), 1600) * g * 0.8)


def timp_roll(mm, dur, g=1.0, rate0=10, rate1=22):
    o = np.zeros((int((dur + 3) * SR), 2))
    t = 0.0
    while t < dur:
        k = t / dur
        put(o, timpani(mm, (0.15 + 0.85 * k**1.8) * g * rng.uniform(0.8, 1.0), 0.9), t)
        t += 1 / (rate0 + (rate1 - rate0) * k)
    return o


def spic(mm, g=1.0, dec=0.11, bright=2800, pan=0.0):
    """one short, bitten string note (spiccato)"""
    n = int((dec * 4) * SR)
    t = np.arange(n) / SR
    f0 = hz(mm)
    x = np.zeros(n)
    for det in (-7, 0, 6):
        ph = np.cumsum(np.full(n, f0 * 2 ** (det / 1200))) / SR + rng.uniform(0, 1)
        x += 2 * (ph % 1) - 1
    x = lp(x, bright, hp=90) * np.minimum(1, t / 0.006) * np.exp(-t / dec)
    return st(x * g * 0.3, pan)


def choir(notes, dur, g=1.0, att=1.0, rel=1.5, vowel="ah"):
    """a choir 'ah': detuned saws through three vocal formants"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    raw = np.zeros(n)
    for mm in notes:
        for det in (-11, -4, 3, 10):
            f = hz(mm) * 2 ** (det / 1200) * (1 + 0.005 * np.sin(2 * np.pi * 5.5 * t + det))
            ph = np.cumsum(f) / SR + rng.uniform(0, 1)
            raw += 2 * (ph % 1) - 1
    F = {"ah": [(750, 1.0, 110), (1150, 0.6, 130), (2700, 0.18, 220)], "oo": [(350, 1.0, 80), (800, 0.35, 110), (2400, 0.05, 200)]}[vowel]
    X = np.fft.rfft(raw)
    fr = np.fft.rfftfreq(n, 1 / SR)
    gk = sum(a * np.exp(-0.5 * ((fr - fc) / bw) ** 2) for fc, a, bw in F) + 0.04
    x = np.fft.irfft(X * gk, n=n)
    x *= adsr(n, att, rel)
    o = np.stack([x, np.roll(x, int(0.011 * SR))], 1)  # a little width
    return o * g * 0.5 / max(1, len(notes)) ** 0.5


def synthbass(mm, dur, g=1.0, cut=900):
    """a pulsing, warm synth bass note: saw plus sub, a quick filter pluck"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = hz(mm)
    ph = np.cumsum(np.full(n, f)) / SR
    x = (2 * (ph % 1) - 1) * 0.6 + np.sin(2 * np.pi * ph * 0.5 * 2) * 0.0 + np.sin(2 * np.pi * f * t) * 0.8
    e = np.exp(-t / (dur * 0.6))
    dark, brt = lp(x, 160), lp(x, cut)
    x = (dark + (brt - dark) * np.exp(-t / 0.07)) * np.minimum(1, t / 0.004) * e * np.minimum(1, (dur - t) / 0.01)
    return st(x * g * 0.55)


def snare(g=1.0, pan=0.0):
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(185 + 60 * np.exp(-t / 0.02)) / SR) * np.exp(-t / 0.07)
    nz = lp(rng.standard_normal(n), 5200, hp=300) * np.exp(-t / 0.13)
    return st((body * 0.8 + nz * 0.9) * np.minimum(1, t / 0.002) * g * 0.6, pan)


def hat(g=1.0, pan=0.25):
    n = int(0.06 * SR)
    t = np.arange(n) / SR
    return st(lp(rng.standard_normal(n), 8500, hp=5000) * np.exp(-t / 0.018) * g * 0.25, pan)


def glitch(dur, g=1.0, dens=14, seed=1):
    """digital rain: tiny pitched blips scattering across the stereo field"""
    r = np.random.default_rng(seed)
    o = np.zeros((int((dur + 0.5) * SR), 2))
    for _ in range(int(dur * dens)):
        at = r.uniform(0, dur)
        n = int(r.uniform(0.01, 0.05) * SR)
        t = np.arange(n) / SR
        f = r.choice([1175, 1397, 1760, 2093, 2349])
        x = np.sign(np.sin(2 * np.pi * f * t)) * np.exp(-t / 0.012)
        put(o, st(lp(x, 4000) * 0.12, r.uniform(-0.9, 0.9)), at)
    return o * g


def tapestop(dur=1.0, g=1.0, mm=m("D3")):
    """the world slowing down: a chord whose pitch and speed sink to nothing"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    sp = (1 - t / dur) ** 1.8
    x = np.zeros(n)
    for k, iv in enumerate((0, 7, 12, 15)):
        ph = np.cumsum(hz(mm + iv) * sp) / SR
        x += (2 * (ph % 1) - 1) * 0.3
    x = lp(x, 2200, hp=40) * np.minimum(1, t / 0.005)
    return st(x * g)


def hit(chord_notes, g=1.0, big=False, at=0.0, bus_brass=None):
    """an orchestral hit on a cut: a brass stab, timpani, the deep boom, a choir 'ah' if big"""
    root = min(chord_notes)
    put(music, brass(chord_notes, 1.4 if big else 0.7, 0.95 * g, att=0.015, rel=1.0 if big else 0.45, bright=3400), at)
    put(fx, timpani(root - 12 if root >= m("C3") else root, 0.9 * g, 1.8 if big else 1.0), at)
    put(fx, boom((0.8 if big else 0.4) * g, 58, 28, 2.8 if big else 1.1), at)
    put(drums, kick(0.6 * g), at)
    if big:
        put(music, choir([x + 12 for x in chord_notes[1:4]], 3.0, 0.7 * g, att=0.04, rel=2.2), at)


V = {k: [m(x) for x in v] for k, v in D.items()}
V["Dm_lo"] = [m(x) for x in ["D2", "A2", "D3", "F3", "A3"]]
V["Bb_lo"] = [m(x) for x in ["Bb1", "F2", "D3", "F3", "Bb3"]]
V["F_lo"] = [m(x) for x in ["F2", "C3", "F3", "A3", "C4"]]
V["C_lo"] = [m(x) for x in ["C2", "G2", "C3", "E3", "G3"]]
V["A_lo"] = [m(x) for x in ["A1", "E2", "A2", "C#3", "E3"]]
V["Dm9_lo"] = [m(x) for x in ["D2", "A2", "D3", "E3", "F3", "A3"]]

BPM = 132
B = 60 / BPM
S16 = B / 4
OST = ["D", "D", "F", "D", "E", "D", "C", "D"]  # the 16th string ostinato, one octave cell


def ostinato(at, dur, root="D3", g=1.0, accent=True, cres=None):
    """the driving 16th spiccato cell, transposed to a chord's root"""
    base = m(root)
    cell = [0, 0, 3, 0, 2, 0, -2, 0]
    i = 0
    while i * S16 < dur:
        tt_ = at + i * S16
        k = (i * S16) / dur
        gg = g * (1.15 if (accent and i % 4 == 0) else 0.8) * (1 if cres is None else (cres[0] + (cres[1] - cres[0]) * k))
        put(music, spic(base + cell[i % 8], gg, pan=0.35 if i % 2 else -0.35), tt_)
        if i % 2 == 0:
            put(music, spic(base + cell[i % 8] - 12, gg * 0.6, dec=0.14, bright=1600), tt_)
        i += 1


def breakbeat(at, dur, g=1.0, fill_at=None):
    """a rounded breakbeat: K . . . S . . K . K . . S . . . (16ths), ghost snares, soft hats"""
    pat_k = {0, 7, 9}
    pat_s = {4, 12}
    ghost = {6, 14}
    i = 0
    while i * S16 < dur:
        tt_ = at + i * S16
        j = i % 16
        if fill_at is not None and tt_ >= fill_at:
            put(drums, snare(g * (0.35 + 0.5 * (tt_ - fill_at) / max(1e-3, at + dur - fill_at)), 0.2 * np.sin(i)), tt_)
        else:
            if j in pat_k:
                put(drums, kick(0.9 * g), tt_)
            if j in pat_s:
                put(drums, snare(0.75 * g), tt_)
            if j in ghost:
                put(drums, snare(0.16 * g, 0.2), tt_)
            if j % 2 == 0:
                put(drums, hat((0.6 if j % 4 == 2 else 0.35) * g, 0.3), tt_)
        i += 1


def bassline(at, dur, root, g=1.0, cut=900):
    i = 0
    while i * (B / 2) < dur:
        oct_ = 12 if i % 4 == 3 else 0
        put(music, synthbass(m(root) + oct_, B / 2 * 0.92, g * (1.0 if i % 2 == 0 else 0.75), cut), at + i * B / 2)
        i += 1




# ================================================================ three style sketches over 19.0-47.0


def pluck(mm, g=1.0, dec=0.25, bright=4200, pan=0.0, shape="saw"):
    """a clean synth pluck: the filter snaps shut, so it reads as a precise, glassy note"""
    n = int((dec * 5) * SR)
    t = np.arange(n) / SR
    f0 = hz(mm)
    x = np.zeros(n)
    for det in (-5, 5):
        ph = np.cumsum(np.full(n, f0 * 2 ** (det / 1200))) / SR + rng.uniform(0, 1)
        x += (2 * (ph % 1) - 1) if shape == "saw" else np.sign(np.sin(2 * np.pi * ph)) * 0.7
    x += np.sin(2 * np.pi * f0 * t) * 0.6
    dark, brt = lp(x, 350), lp(x, bright, hp=120)
    x = (dark + (brt - dark) * np.exp(-t / (dec * 0.35))) * np.exp(-t / dec) * np.minimum(1, t / 0.002)
    return st(x * g * 0.25, pan)


def echo(x, dt, fb=0.35, n=4, pingpong=True, dark=3500):
    """a tempo delay: each repeat darker and alternating sides"""
    o = np.zeros((len(x) + int(dt * n * SR) + 1, 2))
    o[: len(x)] += x
    y = x.copy()
    for k in range(1, n + 1):
        y = lp(y, dark) * fb
        if pingpong:
            y = y[:, ::-1]
        i = int(k * dt * SR)
        o[i : i + len(y)] += y
    return o


def glass_pad(notes, dur, g=1.0, att=1.5, rel=2.0, bright=2600):
    """a wide, glassy pad: detuned saws, a sine an octave up, a slow shimmer"""
    o = strings(notes, dur, g * 0.8, att=att, rel=rel, bright=bright, spread=0.9, vib=0.0015)
    n = int(dur * SR)
    t = np.arange(n) / SR
    sh = np.zeros(n)
    for mm in notes:
        sh += np.sin(2 * np.pi * hz(mm + 12) * t + rng.uniform(0, 6)) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.3 * t + mm))
    o += st(sh * adsr(n, att, rel) * 0.05 * g / len(notes) ** 0.5)
    return o


def sub(mm, dur, g=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * hz(mm) * t) * np.minimum(1, t / 0.01) * np.exp(-t / (dur * 0.7)) * np.minimum(1, (dur - t) / 0.01)
    return st(x * g * 0.7)


def tick(g=1.0, f=2600, pan=0.0):
    n = int(0.03 * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.004) + lp(rng.standard_normal(n), 6000, hp=2000) * np.exp(-t / 0.003) * 0.4
    return st(x * g * 0.22, pan)


def snap(g=1.0):
    """a tight, precise impact for a part locking home: a short punch, a dull body, a sub tail; nothing sharp"""
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    k = np.sin(2 * np.pi * np.cumsum(50 + 90 * np.exp(-t / 0.025)) / SR) * np.exp(-t / 0.22)
    body = lp(rng.standard_normal(n), 2200, hp=250) * np.exp(-t / 0.035) * 0.5
    tail = np.sin(2 * np.pi * 38 * t) * np.exp(-t / 0.6) * np.minimum(1, t / 0.02) * 0.5
    return st((k + body + tail) * np.minimum(1, t / 0.0015) * g * 0.8)


def clap(g=1.0, pan=0.0):
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    e = np.zeros(n)
    for d in (0.0, 0.009, 0.019):
        i = int(d * SR)
        e[i:] += np.exp(-(t[: n - i]) / (0.008 if d < 0.019 else 0.09))
    x = lp(rng.standard_normal(n), 3800, hp=700) * e
    return st(x * g * 0.35, pan)


def organ(notes, dur, g=1.0, att=2.0, rel=2.5):
    """a cathedral-scale synth organ: pure sine stops at the octave and the fifth, a slow tremble"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for mm in notes:
        f = hz(mm)
        for mult, a in ((0.5, 0.5), (1, 1.0), (1.5, 0.3), (2, 0.45), (3, 0.15), (4, 0.12)):
            x += a * np.sin(2 * np.pi * f * mult * t + rng.uniform(0, 6))
    x *= (1 + 0.06 * np.sin(2 * np.pi * 4.2 * t)) * adsr(n, att, rel)
    x = lp(x, 3000)
    return np.stack([x, np.roll(x, int(0.017 * SR))], 1) * g * 0.22 / len(notes) ** 0.5


def braam(mm, dur=2.6, g=1.0):
    """the arrival horn: a giant low brass blast with a sub under it, swelling and fading"""
    o = brass([mm, mm + 12, mm + 7], dur, g, att=0.18, rel=1.4, bright=1800, spread=0.7)
    o = np.tanh(o * 2.2) / 2.2
    return add_(o, sub(mm - 12, dur, g * 0.9))


def add_(*xs):
    o = np.zeros((max(len(x) for x in xs), 2))
    for x in xs:
        o[: len(x)] += x
    return o


def riser(dur, g=1.0, f0=200, f1=2400):
    n = int(dur * SR)
    t = np.arange(n) / SR
    k = t / dur
    f = f0 * (f1 / f0) ** (k**1.3)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3 + lp(rng.standard_normal(n), 3000, hp=400) * 0.5 * k
    return st(x * k**2.2 * g * np.minimum(1, (dur - t) / 0.01))




# ================================================================ take 5: the robot groove, with real F1 sound and a
# commentary remix. Music: a feel-good 116 bpm groove (original). F1: our own synthesised V12, kept subtle. Commentary: original lines, synthetic voices (commentary.py),
# each finished in an 'era' (tape / 90s broadcast / modern) and chopped like a remix, low under the music.
import os

COMM = os.environ.get("COMM", os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio", "commentary"))
comm = np.zeros((N + PAD, 2))
rec = np.zeros((N + PAD, 2))


def load(path):
    w = wave.open(path)
    ch, sr_, nf = w.getnchannels(), w.getframerate(), w.getnframes()
    a = np.frombuffer(w.readframes(nf), np.int16).astype(np.float64) / 32768
    a = a.reshape(-1, ch)
    if ch == 1:
        a = np.repeat(a, 2, 1)
    assert sr_ == SR, path
    return a


def speed(x, r):
    """play faster (r>1) or slower (r<1): pitch and time together, like tape"""
    n = int(len(x) / r)
    t = np.arange(n) * r
    return np.stack([np.interp(t, np.arange(len(x)), x[:, c]) for c in range(2)], 1)


# ---------------------------------------------------------------- our own V12 (no recordings): a firing-pulse engine
def engine(rpm, thr=1.0, seed=0):
    """a V12 built from its combustion: 6 firing pulses per crank revolution (one every 60 deg), each cylinder a
    little different (which gives the half-order rasp of a real engine), combustion noise riding each pulse, then
    the exhaust: resonances at ~320 Hz, ~1.05 kHz and ~2.4 kHz, a soft top, a warm saturator. rpm: per-sample array.
    thr (0..1): throttle, sharper pulses and more rasp when open. Returns mono, about -12 dB RMS."""
    r = np.random.default_rng(seed)
    n = len(rpm)
    thr = np.broadcast_to(np.asarray(thr, float), (n,))
    fire = np.cumsum(rpm / 60.0) / SR * 6.0
    idx = np.floor(fire).astype(np.int64)
    f = fire - idx
    amp = 1 + 0.16 * r.standard_normal(12)
    k = 8 + 8 * thr
    pulse = amp[idx % 12] * np.exp(-f * k) * (1 - np.exp(-f * 90))
    nz = lp(r.standard_normal(n), 6500, hp=700)
    x = pulse + nz * pulse * (0.12 + 0.22 * thr)
    x -= lp(x, 25)
    X = np.fft.rfft(x)
    fr = np.fft.rfftfreq(n, 1 / SR)
    gk = 0.35 + sum(a * np.exp(-0.5 * ((fr - fc) / bw) ** 2) for fc, a, bw in ((320, 2.2, 130), (1050, 1.5, 280), (2400, 0.7, 550)))
    gk = gk / np.sqrt(1 + (fr / 5200) ** 4) / np.sqrt(1 + (55 / np.maximum(fr, 1)) ** 4)
    x = np.fft.irfft(X * gk, n=n)
    x /= np.sqrt(np.mean(x**2)) + 1e-9
    x = np.tanh(x * 0.8) / 0.8
    return x * 0.25


def eng_pass(dur, rpm0, rpm1, d=6.0, v=75.0, left_to_right=True, shift=None, peak=0.5, seed=1, bright=1.0):
    """a car passing the camera: Doppler, 1/r level, air absorption, a pan sweep; peak = closest point (0..1 of dur)"""
    n = int(dur * SR)
    t = np.arange(n) / SR - dur * peak
    x_ = v * t
    r = np.sqrt(d * d + x_ * x_)
    vr = v * x_ / r
    dop = 343.0 / (343.0 + vr)
    k = np.arange(n) / n
    rpm = rpm0 + (rpm1 - rpm0) * k
    if shift is not None:
        s = np.clip((k - shift) / 0.03, 0, 1)
        rpm = rpm - 1600 * s * np.exp(-np.maximum(k - shift, 0) / 0.16)
    near = d / r
    y = engine(rpm * dop, 0.6 + 0.4 * near, seed)
    dark = lp(y, 900)
    y = dark + (y - dark) * near ** (1.4 / bright)
    y *= near**1.1
    pan = np.clip(x_ / (np.abs(x_) + d), -1, 1) * (1 if left_to_right else -1)
    return np.stack([y * np.sqrt((1 - pan) / 2) * 1.41, y * np.sqrt((1 + pan) / 2) * 1.41], 1)


def eng_bed(dur, rpm=3200, wobble=180, seed=2, hi=4500):
    """an engine running steadily nearby (the piston shots): a low, slightly wandering rpm, part throttle"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    rr = rpm + wobble * lp(np.random.default_rng(seed).standard_normal(n), 1.2) * 8 + 0.0 * t
    y = lp(engine(rr, 0.35, seed), hi)
    return st(y)


def eng_rev(rpm_curve, thr=1.0, seed=3, hi=5200):
    return st(lp(engine(rpm_curve, thr, seed), hi))


def grid_start(dur=2.6, seed=4):
    """a grid launching in the distance: four engines blipping at idle, then all away, echoing off the stands"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    o = np.zeros((n, 2))
    for c in range(4):
        go = 0.55 + 0.05 * c
        blip = 900 * np.exp(-((t - 0.2 - 0.07 * c) / 0.08) ** 2)
        rpm = np.where(t < go, 4200 + blip, 4200 + 7600 * (1 - np.exp(-(t - go) / 0.45)))
        y = lp(engine(rpm, np.where(t < go, 0.3, 1.0), seed + c), 1800)
        o += st(y * (0.8 - 0.12 * c), [-0.5, 0.4, -0.15, 0.6][c])
    o *= (np.minimum(1, t / 0.1) * np.minimum(1, (dur - t) / 0.7))[:, None]
    return hall(np.vstack([o, np.zeros((int(2.0 * SR), 2))]), 2.6, 0.5, 2500, seed=21)


def place(x, at, g, fade_in=0.15, fade_out=0.3):
    n = len(x)
    tt_ = np.arange(n) / SR
    e = np.minimum(1, tt_ / fade_in) * np.minimum(1, (n / SR - tt_) / fade_out)
    put(rec, x * e[:, None], at, g)


def era(x, kind, seed=0):
    """the finish of a decade: 'tape' (narrow, wobbling, a little hiss), '90s' (broadcast band, warm), 'modern' (clean)"""
    r = np.random.default_rng(seed)
    n = len(x)
    t = np.arange(n) / SR
    if kind == "tape":
        wob = 1 + 0.004 * np.sin(2 * np.pi * 0.9 * t) + 0.002 * np.sin(2 * np.pi * 6.3 * t)
        idx = np.clip(np.cumsum(wob) - 1, 0, n - 1)
        x = np.interp(idx, np.arange(n), x)
        x = lp(x, 3000, hp=380, order=3)
        x = np.tanh(x * 2.2) / 2.2 * 1.6
        x += lp(r.standard_normal(n), 5000, hp=1500) * 0.006
    elif kind == "90s":
        x = lp(x, 4800, hp=220, order=3)
        x = np.tanh(x * 1.6) / 1.6 * 1.3
    else:
        x = lp(x, 7500, hp=130)
    return x


def line(cid, at, kind, g=1.0, pan=0.0, r=1.0, stut=0, cut=None, verb=0.0):
    """drop a commentary line in: optional tape-speed change, a remix stutter of its first syllable, a hard cut"""
    x = load(os.path.join(COMM, cid + ".wav"))[:, 0]
    if r != 1.0:
        x = speed(np.stack([x, x], 1), r)[:, 0]
    if stut:
        seg = x[: int(0.13 * SR)] * np.minimum(1, (0.13 - np.arange(int(0.13 * SR)) / SR) / 0.01)
        x = np.concatenate([seg] * stut + [x])
    if cut is not None:
        x = x[: int(cut * SR)]
        x *= np.minimum(1, (len(x) / SR - np.arange(len(x)) / SR) / 0.008)
    x = era(x, kind, sum(map(ord, cid)) % 99)
    o = st(x, pan)
    if verb:
        o = echo(o, 60 / 116 * 0.75, verb, 3, True, 2500)
    put(comm, o, at, g)


T = 60 / 116
S = T / 4
BL = [0, None, 0, 12, None, 10, None, 7, 0, None, 0, None, 3, None, 5, 7]
CH = [("Dm7", [m("D4"), m("F4"), m("A4"), m("C5")], 0), ("Gm7", [m("D4"), m("F4"), m("G4"), m("Bb4")], 5),
      ("Bbmaj7", [m("D4"), m("F4"), m("A4"), m("Bb4")], -4), ("A7", [m("C#4"), m("E4"), m("G4"), m("A4")], 7)]
STAB = [2, 5, 7, 10, 14]
HOOK = [("A5", 0), ("C6", 2), ("D6", 3), ("C6", 6), ("A5", 7), ("G5", 10), ("A5", 12)]


def groove(at, end, cut=1300, kick_on=True, claps=True, hats=True, stabs=True, g=1.0, stab_cut=3600, bar0=0):
    """the groove from `at` to `end`, bar-aligned from `at`"""
    bar = 0
    while at + bar * 4 * T < end:
        a0 = at + bar * 4 * T
        name, notes, br = CH[(bar + bar0) % 4]
        for j in range(16):
            tt_ = a0 + j * S
            if tt_ >= end:
                break
            k = (tt_ - at) / max(1e-3, end - at)
            c_ = cut(k) if callable(cut) else cut
            b = BL[j]
            if b is not None:
                put(music, synthbass(m("D2") + br + b, S * 1.6, 0.8 * g, c_), tt_)
            if kick_on and j % 4 == 0:
                put(drums, kick(0.85 * g), tt_)
            if claps and j % 8 == 4:
                put(drums, clap(0.7 * g, 0.1), tt_)
                put(drums, snare(0.3 * g), tt_)
            if hats and j % 2 == 1:
                put(drums, hat((0.55 if j % 4 == 2 else 0.4) * g), tt_)
            if stabs and j in STAB:
                for q, nn in enumerate(notes):
                    put(music, pluck(nn, 0.3 * g, 0.12, stab_cut(k) if callable(stab_cut) else stab_cut, 0.4 * (q - 1.5) / 1.5), tt_)
        bar += 1


CUTS = [26.3, 27.4, 28.6, 29.6, 31.0, 32.4, 33.6, 35.0, 36.3]

# ---- our own engines, replacing the recordings (gains calibrated to the approved v5 balance)
G_ = {'grid': 0.027, 'pass1': 1.6, 'bed1': 0.34, 'slow': 1.75, 'launch': 0.65, 'bedm': 0.255, 'pass2': 0.88, 'pass3': 2.0, 'hero': 0.22, 'scream': 1.3}
def gg(k, d=1.0): return G_.get(k, d)
place(grid_start(2.6), -0.1, gg("grid"), 0.05, 0.6)
place(eng_pass(3.2, 8000, 10200, d=6.0, v=68, left_to_right=True, shift=0.62, peak=0.5, seed=11), 5.15 - 1.6, gg("pass1"))
place(eng_bed(4.6, 3200, seed=12), 9.3, gg("bed1"), 0.8, 0.8)
place(eng_pass(4.1, 3200, 3900, d=9.0, v=30, left_to_right=False, peak=0.88, seed=13, bright=0.6), 19.45 - 3.6, gg("slow"), 1.0, 0.25)
n_ = int(2.75 * SR); tt_ = np.arange(n_) / SR
rpm_ = 4300 + 8500 * (tt_ / 2.75) ** 1.4
rpm_ -= 1500 * np.clip((tt_ - 1.55) / 0.05, 0, 1) * np.exp(-np.maximum(tt_ - 1.55, 0) / 0.25)
place(eng_rev(rpm_, np.clip(0.4 + tt_ / 1.5, 0, 1), seed=14), 21.9, gg("launch"), 0.6, 0.05)
place(eng_bed(4.6, 3300, seed=15), 25.0, gg("bedm"), 0.4, 0.3)
place(eng_bed(4.0, 3300, seed=16), 31.0, gg("bedm"), 0.3, 0.3)
place(eng_bed(1.7, 3300, seed=17), 36.3, gg("bedm"), 0.2, 0.3)
place(eng_pass(1.9, 9000, 10600, d=5.5, v=80, left_to_right=True, peak=0.42, seed=18), 30.3 - 0.8, gg("pass2"))
place(eng_pass(1.9, 9400, 11000, d=5.0, v=84, left_to_right=False, peak=0.37, seed=19), 35.65 - 0.7, gg("pass3"))
n_ = int(6.5 * SR); tt_ = np.arange(n_) / SR
rpm_ = 6600 + 1300 * np.sin(2 * np.pi * tt_ / 3.2 - 1.0) + 2200 * (tt_ / 6.5) ** 2
place(eng_rev(rpm_, 0.7, seed=20, hi=5000), 38.0, gg("hero"), 1.0, 0.6)
place(eng_pass(2.1, 11400, 12800, d=4.0, v=95, left_to_right=True, peak=0.57, seed=21), 44.85 - 1.2, gg("scream"), 0.3, 0.6)

# --- 0-1 cold open: the start line (a real Goodwood start, echoing), the first commentary line on old tape
line("c01", 0.05, "tape", 0.8, -0.2)
for i in range(4):
    put(fx, tick(0.5, 2600, 0.4 if i % 2 else -0.4), 0.1 + i * T / 2)
# --- 1.0 PRESENTS: a snap, a soft pulse waiting
put(fx, snap(0.9), 1.0)
put(fx, boom(0.6, 54, 28, 2.0), 1.0)
groove(1.0, 3.0, cut=260, kick_on=False, claps=False, hats=True, stabs=False, g=0.6)
put(fx, riser(1.4, 0.3, 300, 2000), 1.6)
# --- 3-8 the car reveal: the groove arrives filtered and opens up; a real V12 pass-by (Alfa Romeo 182)
put(fx, snap(0.9), 3.0)
groove(3.0, 8.0, cut=lambda k: 350 + 700 * k, claps=False, stabs=True, stab_cut=lambda k: 1200 + 1800 * k, g=0.8)
line("c02", 3.35, "modern", 0.7, 0.25)
# --- 8.0 ONE ENGINE. -> 9.3 the trumpets: the claps come in
put(fx, snap(1.0), 8.0)
put(fx, boom(0.6, 54, 28, 2.0), 8.0)
groove(8.0, 9.3, cut=500, kick_on=False, claps=False, hats=True, stabs=False, g=0.7)
put(fx, reverse_swell(0.6, 0.35, m("D3")), 8.7)
put(fx, snap(0.8), 9.3)
groove(9.3, 14.0, cut=1100, g=0.9)
line("c03", 9.55, "90s", 0.7, -0.25)
# --- 14.0 TWELVE CYLINDERS. -> 15.3 BULLET TIME: the groove tape-stops; a slow heart; the car passes in slow motion
put(fx, snap(1.0), 14.0)
put(fx, boom(0.6, 54, 28, 2.0), 14.0)
groove(14.0, 15.15, cut=1100, g=0.85, bar0=0)
put(fx, tapestop(0.9, 0.3, m("D3")), 15.1)
put(fx, boom(0.5, 44, 24, 3.0), 15.3)
put(music, glass_pad([m("D4"), m("E4"), m("A4"), m("D5")], 4.6, 0.5, att=0.8, rel=1.0), 15.3)
for at in (15.9, 16.95, 18.0, 19.05):
    put(drums, kick(0.5), at)
    put(drums, kick(0.28), at + 0.28)
line("c04", 16.2, "tape", 0.65, 0.0, r=0.82)
put(fx, reverse_swell(0.9, 0.5, m("C3")), 18.9)

# --- 19.8 top-down: snap back; the groove's intro returns and builds through 13,000 RPM.
put(fx, snap(0.9), 19.8)
i = 0
while 19.8 + i * S < 24.55:
    tt_ = 19.8 + i * S
    k = (tt_ - 19.8) / 4.8
    b = BL[i % 16]
    if b is not None:
        put(music, synthbass(m("D2") + b, S * 1.6, 0.55 + 0.25 * k, 300 + 900 * k), tt_)
    if i % 8 == 4:
        put(drums, clap(0.4 + 0.3 * k, 0.1), tt_)
    if i % 2 == 1:
        put(drums, hat(0.3 + 0.3 * k), tt_)
    if i % 4 == 0 and tt_ >= 21.8:
        put(drums, kick(0.6 + 0.3 * k), tt_)
    i += 1
put(fx, snap(0.75), 21.8)
put(fx, snap(0.5), 23.0)
put(fx, riser(2.4, 0.35, 300, 2600), 22.2)
line("c05", 21.95, "modern", 0.7, 0.2)
line("c06", 23.75, "modern", 0.6, -0.15, cut=0.82)  # cut off by the silence: a cliffhanger
# 24.6-25.0: silence (the master's gate)

# --- 25.0 THE DROP: the full groove; snaps and whooshes on every cut; the commentary remix rides the cuts
put(fx, snap(1.1), 25.0)
put(fx, boom(0.7, 56, 28, 2.0), 25.0)
groove(25.0, 44.6, cut=1300, g=1.0)
bar = 0
while 38.0 + bar * 4 * T < 44.6:
    put(music, strings([x + 12 for x in CH[bar % 4][1]], 4 * T + 0.4, 0.33, att=0.1, rel=0.4, bright=3000), 38.0 + bar * 4 * T)
    bar += 1
for i, c in enumerate(CUTS):
    put(fx, snap(0.85), c)
    put(fx, whoosh(0.45, 0.26, 0.85, -0.5 if i % 2 else 0.5, 0.5 if i % 2 else -0.5, 2800), c - 0.38)
# the engine under the piston shots (subtle), ducked out on the two car shots, which get real pass-bys instead
REMIX = [("c07", 26.35, "90s", 0.25), ("c08", 27.45, "modern", -0.25), ("c09", 28.65, "modern", 0.3),
         ("c10", 29.65, "tape", -0.3), ("c11", 31.05, "90s", 0.25), ("c12", 32.45, "modern", -0.2),
         ("c13", 35.05, "90s", 0.3)]
for cid, at, kind, pan in REMIX:
    line(cid, at, kind, 0.62, pan)
line("c14", 36.35, "modern", 0.68, 0.0, stut=2, verb=0.3)  # "num-num-Number one!"

# --- 38 the hero: the hook; the engine sings underneath (a real V12 revving bed, subtle)
put(fx, snap(0.9), 38.0)
for rep in range(3):
    base = 38.0 + rep * 2 * 4 * T
    for nm, s16 in HOOK:
        if base + s16 * S < 44.5:
            put(music, echo(pluck(m(nm), 0.6, 0.3, 4000, 0, "sq"), 3 * S, 0.3, 3), base + s16 * S)
line("c15", 39.2, "tape", 0.6, -0.2)
line("c16", 41.7, "modern", 0.62, 0.2, verb=0.25)
line("c17", 43.55, "90s", 0.62, 0.0)

# --- 45 the title: the last scream past the camera (the Ferrari 312/68 V12) lands on the biggest snap
put(fx, reverse_swell(0.9, 0.5, m("D3")), 44.1)
put(fx, snap(0.85), 45.0)
put(fx, boom(0.65, 56, 27, 3.0), 45.0)
put(music, strings([m("D3"), m("A3"), m("C4"), m("F4"), m("A4"), m("E5")], 5.5, 0.7, att=0.05, rel=3.2, bright=3000), 45.0)
put(music, echo(pluck(m("D5"), 0.6, 0.6, 3600, 0, "sq"), 3 * S, 0.4, 5), 45.0)

# --- 50 COMING SOON: the groove once more, filtered and far away, a last line, a final snap
put(fx, snap(0.6), 50.0)
groove(50.0, 54.0, cut=lambda k: 700 - 400 * k, claps=True, stabs=True, stab_cut=lambda k: 2400 - 1400 * k, g=0.55)
for nm, s16 in HOOK[:5]:
    put(music, echo(pluck(m(nm), 0.4, 0.3, 3000, 0, "sq"), 3 * S, 0.35, 4), 50.0 + s16 * S)
line("c18", 51.0, "modern", 0.75, 0.0, verb=0.35)
put(fx, snap(0.35), 52.6)
put(music, strings([m("D3"), m("A3"), m("F4")], 2.4, 0.4, att=0.05, rel=1.8, bright=1500), 52.6)

# ---------------------------------------------------------------- mix and master
music = hall(music, 3.6, 0.32, 5200, seed=3)
fx = hall(fx, 2.4, 0.28, 3000, seed=9)
car = hall(car, 1.2, 0.14, 4000, seed=11)
drums = hall(drums, 1.0, 0.12, 3000, seed=13)
comm = hall(comm, 1.1, 0.16, 3500, seed=17)
rec = hall(rec, 1.4, 0.12, 4000, seed=19)
rec = lp(rec, 5200)  # tame the engines' 5-8 kHz edge
mix = music * 1.0 + fx * 0.9 + car * 0.8 + drums * 0.85 + comm * 1.0 + rec * 1.0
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
KEYS = [(0, -3.0), (14.0, -2.5), (21.8, -1.5), (24.5, 0.0), (25.0, -1.0), (37.9, -1.0), (38.0, -0.5), (44.0, 0.0),
        (44.3, -2.0), (44.95, -2.5), (45.0, 2.5), (49.5, 1.0), (50.0, -2.0), (55.0, -3.0)]
fad = 10 ** (np.interp(tt, [k[0] for k in KEYS], [k[1] for k in KEYS]) / 20)
mix *= fad[:, None]
mix = lp(mix, 13000, hp=28)
mid, side = (mix[:, 0] + mix[:, 1]) / 2, (mix[:, 0] - mix[:, 1]) / 2
side = (side - lp(side, 150)) * 0.8  # everything under 150 Hz in mono, for phone speakers
mix = np.stack([mid + side, mid - side], 1)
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
