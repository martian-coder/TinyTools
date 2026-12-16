"""The teaser's soundtrack, take 4: an epic, Matrix-flavoured trailer cue (an original composition, not a copy).
Orchestral brass stabs, timpani and a deep boom land on every cut; a driving 16th spiccato string ostinato and a
pulsing synth bass carry the drive; a rounded breakbeat comes in after the drop; the bullet-time orbit slows the
world down (a tape stop, a suspended choir, a slow heartbeat, the car passing in slow motion); a horn theme soars
over the hero shot; the title lands on the biggest hit. Smooth V12 Doppler pass-bys on the car shots only. Every
part is rounded off at the top and the master is gentle, so it hits hard without hurting. Every sound is synthesised.

D minor, 132 bpm. Build: Dm - Bb - F - C - A (the dominant) -> drop: Dm - Bb - F - C.

usage: python3 sound_sketches.py out.wav A|B|C   (three style sketches; the usable window is 19.0-47.0)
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
STYLE = sys.argv[2] if len(sys.argv) > 2 else "A"
CUTS = [26.3, 27.4, 28.6, 29.6, 31.0, 32.4, 33.6, 35.0, 36.3]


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


# ---------------------------------------------------------------- A: SLEEK TECH REVEAL
if STYLE == "A":
    T = 60 / 124
    S = T / 4
    # top-down 19.8: a clean pulse and a glass pad, ticks on the 16ths
    put(music, glass_pad([m("D3"), m("A3"), m("E4"), m("F4")], 5.0, 0.6, att=0.6, rel=1.0), 19.8)
    put(fx, snap(0.8), 19.8)
    i = 0
    while 19.8 + i * S < 24.55:
        tt_ = 19.8 + i * S
        k = (tt_ - 19.8) / 4.8
        put(fx, tick(0.5 + 0.6 * k, 2400 if i % 4 else 3200, 0.4 if i % 2 else -0.4), tt_)
        if i % 2 == 0:
            put(music, sub(m("D2"), T / 2 * 0.9, 0.35 + 0.4 * k), tt_)
        i += 1
    # the arpeggio rises as the build climbs (21.8-24.6)
    ARP = [0, 7, 12, 15, 19, 15, 12, 7]
    i = 0
    while 21.8 + i * S < 24.55:
        tt_ = 21.8 + i * S
        k = (tt_ - 21.8) / 2.8
        put(music, echo(pluck(m("D4") + ARP[i % 8] + (12 if k > 0.6 else 0), 0.5 + 0.5 * k, 0.18, 2500 + 3000 * k, 0.5 * np.sin(i)), 3 * S, 0.3, 3), tt_)
        i += 1
    put(fx, snap(0.7), 21.8)
    put(fx, snap(0.55), 23.0)
    put(fx, riser(2.6, 0.45), 22.0)
    put(fx, reverse_swell(0.9, 0.5, m("D3")), 23.7)
    # the drop 25.0: the sub pulse, a four-on-the-floor kick, the arpeggio in full, a snap on every cut
    put(fx, snap(1.2), 25.0)
    put(fx, boom(0.8, 54, 28, 2.4), 25.0)
    prog = [("D", [0, 3, 7]), ("Bb", [-4, 0, 3]), ("F", [3, 7, 10]), ("C", [-2, 2, 5])]
    BAR = 4 * T
    bar = 0
    while 25.0 + bar * BAR < 44.6:
        at = 25.0 + bar * BAR
        rt, tri = prog[(bar // 2) % 4]
        root = m("D3") + {"D": 0, "Bb": -4, "F": 3, "C": -2}[rt]
        du = min(BAR, 44.6 - at)
        hero = at >= 38.0
        put(music, glass_pad([root + 12 + x for x in tri] + [root + 24], du + 0.5, 0.5 if not hero else 0.65, att=0.1, rel=0.6), at)
        for j in range(16):
            tt_ = at + j * S
            if tt_ >= 44.6:
                break
            if j % 4 == 0:
                put(drums, kick(0.85), tt_)
            if j % 8 == 4:
                put(drums, clap(0.55 if not hero else 0.7, 0.1), tt_)
            if j % 2 == 1:
                put(drums, hat(0.45, 0.3), tt_)
            put(music, sub(root - 12, S * 0.85, 0.35 if j % 4 else 0.12), tt_ + (S * 0.5 if j % 4 == 0 else 0))
            note = root + 12 + [tri[0], tri[1], tri[2], tri[0] + 12][j % 4] + (12 if hero and j % 8 >= 4 else 0)
            put(music, pluck(note, 0.55, 0.16, 4200 if hero else 3400, 0.45 * np.sin(j * 1.3)), tt_)
        bar += 1
    for i, c in enumerate(CUTS):
        put(fx, snap(0.75), c)
        put(fx, whoosh(0.5, 0.3, 0.85, -0.5 if i % 2 else 0.5, 0.5 if i % 2 else -0.5, 2600), c - 0.42)
    # hero 38: a lead melody on a soft square pluck with echo
    put(fx, snap(1.0), 38.0)
    for nm, at in [("A5", 38.0), ("F5", 38.75), ("E5", 39.5), ("D5", 40.25), ("A5", 41.6), ("C6", 42.35), ("D6", 43.1)]:
        put(music, echo(pluck(m(nm), 0.7, 0.5, 3600, 0, "sq"), 3 * S, 0.35, 4), at)
    passby(30.2, 2.8, 8800, 10400, d=5.5, v=80, g=0.5, left_to_right=True)
    passby(35.6, 2.6, 9000, 10600, d=5.0, v=84, g=0.5, left_to_right=False)
    # title 45: everything stops on one big snap and a wide chord that rings out
    put(fx, reverse_swell(1.0, 0.6, m("D3")), 44.0)
    put(fx, snap(1.3), 45.0)
    put(fx, boom(1.0, 56, 27, 3.2), 45.0)
    put(music, glass_pad([m("D3"), m("A3"), m("D4"), m("E4"), m("A4")], 6.0, 0.8, att=0.05, rel=3.5, bright=3000), 45.0)
    put(music, echo(pluck(m("D5"), 0.7, 0.8, 3000), 3 * S, 0.4, 5), 45.0)

# ---------------------------------------------------------------- B: ARRIVAL (the alien ships)
if STYLE == "B":
    T = 60 / 120
    # top-down 19.8: a vast organ chord, a clock ticking, the ship's horn
    put(music, organ([m("D3"), m("A3"), m("D4"), m("F4")], 5.0, 0.8, att=0.8, rel=1.0), 19.8)
    put(fx, braam(m("D2"), 2.4, 0.6), 19.8)
    for i in range(int(4.8 / T * 2)):
        tt_ = 19.8 + i * T / 2
        if tt_ < 24.55:
            put(fx, tick(0.7 if i % 2 == 0 else 0.4, 1900, 0.3 if i % 2 else -0.3), tt_)
    put(fx, braam(m("A1"), 2.6, 0.75), 21.8)
    put(music, organ([m("A2"), m("E3"), m("A3"), m("C#4"), m("E4")], 2.9, 0.9, att=2.2, rel=0.05), 21.8)
    put(music, strings([m("A4"), m("C#5"), m("E5"), m("A5")], 2.8, 0.45, att=2.4, rel=0.02, bright=3000, vib=0.007), 21.8)
    put(fx, riser(2.7, 0.4, 120, 1800), 21.9)
    put(fx, timp_roll(m("A1"), 1.4, 0.45, 8, 24), 23.15)
    put(fx, reverse_swell(0.9, 0.55, m("A2")), 23.7)
    # the drop 25.0: two braams, the organ in full, a slow, enormous half-time pulse with timpani
    put(fx, braam(m("D2"), 3.0, 1.0), 25.0)
    put(fx, boom(1.0, 52, 26, 3.4), 25.0)
    prog = [("D", ["D3", "A3", "D4", "F4", "A4"]), ("Bb", ["Bb2", "F3", "D4", "F4", "Bb4"]), ("F", ["F2", "C3", "A3", "C4", "F4"]),
            ("C", ["C3", "G3", "E4", "G4", "C5"])]
    BAR = 4 * T
    bar = 0
    while 25.0 + bar * BAR < 44.6:
        at = 25.0 + bar * BAR
        rt, ns = prog[bar % 4]
        du = min(BAR, 44.6 - at)
        hero = at >= 38.0
        put(music, organ([m(x) for x in ns], du + 0.6, 0.7 if not hero else 0.85, att=0.15, rel=0.8), at)
        put(music, strings([m(x) + 12 for x in ns[2:]], du + 0.5, 0.3 if not hero else 0.42, att=0.3, rel=0.6, bright=2800), at)
        # an 8th pulse on the organ's root, Interstellar-style
        for j in range(8):
            tt_ = at + j * T / 2
            if tt_ >= 44.6:
                break
            put(music, pluck(m(ns[0]) + 12, 0.35, 0.22, 1800, 0.3 if j % 2 else -0.3), tt_)
            if j % 4 == 0:
                put(fx, timpani(m(ns[0]) - 12 if m(ns[0]) >= m("C3") else m(ns[0]), 0.6), tt_)
            if j == 4:
                put(drums, snare(0.45), tt_)
            if j % 2 == 0:
                put(drums, kick(0.6), tt_)
        bar += 1
    for i, c in enumerate(CUTS):
        put(fx, boom(0.45, 60, 30, 1.2), c)
        put(fx, timpani(m("D2"), 0.55), c)
        put(fx, whoosh(0.6, 0.35, 0.85, -0.5 if i % 2 else 0.5, 0.5 if i % 2 else -0.5, 2200), c - 0.5)
    put(fx, braam(m("F2"), 2.2, 0.7), 31.0)
    put(fx, braam(m("C2"), 2.2, 0.7), 35.0)
    passby(30.2, 2.8, 8800, 10400, d=5.5, v=80, g=0.45, left_to_right=True)
    passby(35.6, 2.6, 9000, 10600, d=5.0, v=84, g=0.45, left_to_right=False)
    # hero 38: the ship's theme on strings and choir over the organ
    put(fx, braam(m("D2"), 2.6, 0.9), 38.0)
    for nm, at, du in [("A4", 38.0, 1.5), ("D5", 39.5, 1.5), ("C5", 41.0, 0.75), ("Bb4", 41.75, 0.75), ("A4", 42.5, 2.0)]:
        put(music, strings([m(nm), m(nm) + 12], du + 0.5, 0.42, att=0.2, rel=0.6, bright=3200, vib=0.006), at)
        put(music, choir([m(nm)], du + 0.5, 0.45, att=0.2, rel=0.6), at)
    # title 45: the biggest braam, the organ held
    put(fx, reverse_swell(1.2, 0.6, m("D3")), 43.8)
    put(fx, braam(m("D2"), 4.0, 1.25), 45.0)
    put(fx, boom(1.0, 52, 26, 3.6), 45.0)
    put(music, organ([m("D2"), m("D3"), m("A3"), m("D4"), m("E4"), m("A4")], 6.0, 1.0, att=0.05, rel=3.5), 45.0)
    put(music, choir([m("D4"), m("A4"), m("E5")], 6.0, 0.55, att=0.1, rel=3.5), 45.0)

# ---------------------------------------------------------------- C: ROBOT GROOVE (feel-good, Boston Dynamics energy)
if STYLE == "C":
    T = 60 / 116
    S = T / 4
    put(fx, snap(0.8), 19.8)
    # a funky filtered intro: the bass and claps building through the 13,000 RPM card
    BL = [0, None, 0, 12, None, 10, None, 7, 0, None, 0, None, 3, None, 5, 7]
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
    put(fx, snap(0.7), 21.8)
    put(fx, snap(0.5), 23.0)
    put(fx, riser(2.4, 0.4, 300, 2600), 22.2)
    # the drop: the full groove, a bright chord stab riff, a hand-clap backbeat, a hook on the hero
    put(fx, snap(1.1), 25.0)
    put(fx, boom(0.7, 56, 28, 2.0), 25.0)
    CH = [("Dm7", [m("D4"), m("F4"), m("A4"), m("C5")], 0), ("Gm7", [m("D4"), m("F4"), m("G4"), m("Bb4")], 5),
          ("Bbmaj7", [m("D4"), m("F4"), m("A4"), m("Bb4")], -4), ("A7", [m("C#4"), m("E4"), m("G4"), m("A4")], 7)]
    STAB = [2, 5, 7, 10, 14]  # syncopated 16ths
    BAR = 4 * T
    bar = 0
    while 25.0 + bar * BAR < 44.6:
        at = 25.0 + bar * BAR
        name, notes, br = CH[bar % 4]
        hero = at >= 38.0
        for j in range(16):
            tt_ = at + j * S
            if tt_ >= 44.6:
                break
            b = BL[j]
            if b is not None:
                put(music, synthbass(m("D2") + br + b, S * 1.6, 0.8, 1300), tt_)
            if j % 4 == 0:
                put(drums, kick(0.85), tt_)
            if j % 8 == 4:
                put(drums, clap(0.75, 0.1), tt_)
                put(drums, snare(0.35), tt_)
            if j % 2 == 1:
                put(drums, hat(0.55 if j % 4 == 2 else 0.4), tt_)
            if j in STAB:
                for q, nn in enumerate(notes):
                    put(music, pluck(nn, 0.32, 0.12, 3600, 0.4 * (q - 1.5) / 1.5), tt_)
        if hero:
            put(music, strings([x + 12 for x in notes], BAR + 0.4, 0.35, att=0.1, rel=0.4, bright=3000), at)
        bar += 1
    for i, c in enumerate(CUTS):
        put(fx, snap(0.6), c)
        put(fx, whoosh(0.45, 0.28, 0.85, -0.5 if i % 2 else 0.5, 0.5 if i % 2 else -0.5, 2800), c - 0.38)
    put(fx, snap(0.9), 38.0)
    HOOK = [("A5", 0), ("C6", 2), ("D6", 3), ("C6", 6), ("A5", 7), ("G5", 10), ("A5", 12)]
    for rep in range(3):
        base = 38.0 + rep * 2 * BAR
        for nm, s16 in HOOK:
            if base + s16 * S < 44.5:
                put(music, echo(pluck(m(nm), 0.6, 0.3, 4000, 0, "sq"), 3 * S, 0.3, 3), base + s16 * S)
    passby(30.2, 2.8, 8800, 10400, d=5.5, v=80, g=0.45, left_to_right=True)
    passby(35.6, 2.6, 9000, 10600, d=5.0, v=84, g=0.45, left_to_right=False)
    put(fx, reverse_swell(0.9, 0.55, m("D3")), 44.1)
    put(fx, snap(1.2), 45.0)
    put(fx, boom(0.9, 56, 27, 3.0), 45.0)
    put(music, strings([m("D3"), m("A3"), m("C4"), m("F4"), m("A4"), m("E5")], 6.0, 0.7, att=0.05, rel=3.5, bright=3000), 45.0)
    put(music, echo(pluck(m("D5"), 0.6, 0.6, 3600, 0, "sq"), 3 * S, 0.4, 5), 45.0)

# ---------------------------------------------------------------- mix and master
music = hall(music, 3.6, 0.32, 5200, seed=3)
fx = hall(fx, 2.4, 0.28, 3000, seed=9)
car = hall(car, 1.2, 0.14, 4000, seed=11)
drums = hall(drums, 1.0, 0.12, 3000, seed=13)
mix = music * 1.0 + fx * 0.9 + car * 0.8 + drums * 0.85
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
KEYS = [(0, -2.0), (21.8, -1.5), (24.5, 0.0), (25.0, 0.5), (38.0, 1.0), (44.9, 1.5), (45.0, 2.0), (55.0, 1.0)]
fad = 10 ** (np.interp(tt, [k[0] for k in KEYS], [k[1] for k in KEYS]) / 20)
mix *= fad[:, None]
mix = lp(mix, 13000, hp=28)
mix /= np.abs(mix).max() / 0.6
mix = np.tanh(mix * 1.3) / np.tanh(1.3) * 0.89
# fade the very end


w = wave.open(sys.argv[1], "wb")
w.setnchannels(2)
w.setsampwidth(2)
w.setframerate(SR)
w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
w.close()
print("wrote", sys.argv[1])
