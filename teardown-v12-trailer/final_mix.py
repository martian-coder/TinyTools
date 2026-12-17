"""The teaser's final mix (v7): the user's own score, made for this video, with our own engine sound laid in under it.

The music plays as written, at its own timing (its hits already land on the picture's key cuts: 21.8, 23.0, 24.6,
25.0, 45.0). Nothing is cut out of it. Our engine (a V12 synthesised from its firing pulses, no recordings) appears
only where the picture shows the car or the engine, and each event is set relative to how loud the music is at that
moment, so it sits under the score and never fights it:

  3.0-8.0    car reveal           a pass-by in the quiet intro
  11.2-15.0  intake trumpets      the engine cranks over, catches, blips and settles to idle
  15.3-19.8  bullet time          a slow-motion pass, low and dark
  21.9-24.6  13,000 RPM build     a launch revving up, cut clean at 24.6 where the music hits
  25-38      montage pistons      a quiet running engine under the piston shots (not on the car shots)
  29.6-31.0  car shot             a pass-by
  34.4-36.3  the music's breath   the car roars through the score's only gap, into the car shot at 35.0
  38-44.6    hero                 the engine revving under the theme
  44.9       title                a last scream past, landing with the music's hit

The COMING SOON card is held at full brightness to 56.2, then fades to black, so the score can finish its own fade
(58 s in all).

usage: python3 final_mix.py <music.mp3> <picture.mp4> <out.mp4> [scratch dir]
"""

import os
import subprocess
import sys
import wave

import numpy as np

MUSIC, PICT, OUT = sys.argv[1:4]
TMP = sys.argv[4] if len(sys.argv) > 4 else "/tmp"
SR = 48000
DUR = 58.0
N = int(DUR * SR)
rng = np.random.default_rng(5)


def lp(x, fc, hp=0.0, order=2):
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = 1 / np.sqrt(1 + (f / fc) ** (2 * order))
    if hp:
        g = g / np.sqrt(1 + (hp / np.maximum(f, 1e-3)) ** (2 * order))
    return np.fft.irfft(X * (g[:, None] if X.ndim == 2 else g), n=len(x), axis=0)


def st(x, pan=0.0):
    return x[:, None] * np.array([[np.sqrt((1 - pan) / 2) * 1.41, np.sqrt((1 + pan) / 2) * 1.41]])


def hall(x, secs, mix, bright=4000, seed=3):
    n = int(secs * SR)
    t = np.arange(n) / SR
    ir = np.random.default_rng(seed).standard_normal((n, 2)) * np.exp(-6.9 * t / secs)[:, None]
    ir = lp(ir, bright)
    ir /= np.sqrt((ir**2).sum(0))
    nfft = 1 << (len(x) + n - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, nfft, axis=0) * np.fft.rfft(ir, nfft, axis=0), nfft, axis=0)[: len(x)]
    return x * (1 - mix) + y * mix * 3.0


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x**2)) + 1e-12)


# ---------------------------------------------------------------- our V12
def engine(rpm, thr=1.0, seed=0):
    """6 firing pulses per crank revolution, each cylinder slightly different (the half-order rasp), combustion
    noise riding each pulse, exhaust resonances at ~320 Hz, ~1.05 kHz, ~2.4 kHz, a soft top and a warm saturator"""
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
    return np.tanh(x * 0.8) / 0.8 * 0.25


def eng_pass(dur, rpm0, rpm1, d=6.0, v=75.0, left_to_right=True, shift=None, peak=0.5, seed=1, bright=1.0):
    """a car passing the camera: Doppler, 1/r level, air absorption, a pan sweep; peak = closest point (0..1 of dur)"""
    n = int(dur * SR)
    t = np.arange(n) / SR - dur * peak
    x_ = v * t
    r = np.sqrt(d * d + x_ * x_)
    dop = 343.0 / (343.0 + v * x_ / r)
    k = np.arange(n) / n
    rpm = rpm0 + (rpm1 - rpm0) * k
    if shift is not None:
        s = np.clip((k - shift) / 0.03, 0, 1)
        rpm = rpm - 1600 * s * np.exp(-np.maximum(k - shift, 0) / 0.16)
    near = d / r
    y = engine(rpm * dop, 0.6 + 0.4 * near, seed)
    dark = lp(y, 900)
    y = (dark + (y - dark) * near ** (1.4 / bright)) * near**1.1
    pan = np.clip(x_ / (np.abs(x_) + d), -1, 1) * (1 if left_to_right else -1)
    return np.stack([y * np.sqrt((1 - pan) / 2) * 1.41, y * np.sqrt((1 + pan) / 2) * 1.41], 1)


def eng_bed(dur, rpm=3300, seed=2, hi=4200):
    """the engine running steadily (the piston shots): a low, slightly wandering rpm, part throttle"""
    n = int(dur * SR)
    rr = rpm + 1400 * lp(np.random.default_rng(seed).standard_normal(n), 1.2)
    return st(lp(engine(rr, 0.35, seed), hi))


def eng_rev(rpm_curve, thr=1.0, seed=3, hi=5000):
    return st(lp(engine(rpm_curve, thr, seed), hi))


def crank_start(dur=3.8, seed=7):
    """the starter motor whirring the engine over (compression chugs), the engine catching, a blip, idle"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    catch = 1.25
    # starter: a geared whine whose speed sags on each compression stroke
    crank_rpm = 190 + 40 * (t / catch)
    comp = np.cumsum(crank_rpm / 60 * 6) / SR
    sag = 1 - 0.12 * (0.5 + 0.5 * np.cos(2 * np.pi * comp))
    ph = np.cumsum(32 * crank_rpm / 60 * sag) / SR  # the starter spins ~32x the crank
    whine = np.sin(2 * np.pi * ph) + 0.4 * np.sin(4 * np.pi * ph) + 0.2 * np.sin(6 * np.pi * ph)
    whine = lp(whine, 2500, hp=120) * (0.5 + 0.5 * sag**6)
    starter_env = np.minimum(1, t / 0.05) * np.clip((catch + 0.15 - t) / 0.15, 0, 1)
    chug = lp(engine(crank_rpm * sag, 0.05, seed), 900) * 1.4
    # the engine: catches at `catch`, blips to ~4,200 rpm, settles to a lumpy ~1,300 rpm idle
    u = np.maximum(t - catch, 0)
    rpm = 1300 + 2900 * (1 - np.exp(-u / 0.09)) * np.exp(-u / 0.35) + 60 * np.sin(2 * np.pi * 1.7 * u)
    rpm = np.where(t < catch, crank_rpm * sag, rpm)
    run = engine(rpm, np.where(t < catch, 0.05, 0.3 + 0.6 * np.exp(-u / 0.4)), seed + 1)
    run_env = np.clip((t - catch + 0.03) / 0.03, 0, 1)
    x = whine * 0.18 * starter_env + chug * (t < catch + 0.05) * 1.2 + run * run_env
    x *= np.minimum(1, (dur - t) / 0.8)
    return st(lp(x, 4800))


# ---------------------------------------------------------------- the music
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", MUSIC, "-ar", str(SR), "-ac", "2", os.path.join(TMP, "music48.wav")], check=True)
w = wave.open(os.path.join(TMP, "music48.wav"))
mus = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2).astype(np.float64) / 32768
music = np.zeros((N, 2))
music[: min(N, len(mus))] = mus[:N]
music *= np.clip((DUR - np.arange(N) / SR) / 0.5, 0, 1)[:, None]

# the cool-down and the zoom into COMING SOON: after the title hit the score sinks (darker and quieter, 46.3-49.2),
# is drawn almost to nothing while a car screams past (49.2-50.0), then snaps back to full on the card at 50.0
tm = np.arange(N) / SR
def ramp(t, a, b):
    return np.clip((t - a) / (b - a), 0, 1)
dark = lp(music, 520)
wdark = ramp(tm, 46.3, 49.2) ** 1.3 * (tm < 50.0)
gdb = -9.0 * ramp(tm, 46.3, 49.2) ** 1.2 - 13.0 * ramp(tm, 49.2, 49.9) ** 1.5
gdb = np.where(tm >= 50.0, 0.0, gdb)
snap_back = ramp(tm, 49.99, 50.0)  # a 10 ms return, under the impact
wdark = wdark * (1 - snap_back)
gdb = gdb * (1 - snap_back)
music = (music * (1 - wdark)[:, None] + dark * wdark[:, None]) * (10 ** (gdb / 20))[:, None]

# ---------------------------------------------------------------- the engine layer, set against the music
eng = np.zeros((N + 4 * SR, 2))
LOG = []


def lay(x, at, rel_db, name, fade_in=0.15, fade_out=0.3, win=None, cap_db=-20.0):
    """place event x at `at`, its RMS (over its loud core) set rel_db against the music's RMS over the same window,
    but never above cap_db absolute (keeps the quiet intro from making a loud engine)"""
    n = len(x)
    tt = np.arange(n) / SR
    e = np.minimum(1, tt / fade_in) * np.minimum(1, (n / SR - tt) / fade_out)
    x = x * e[:, None]
    a, b = win if win else (at, at + n / SR)
    core = x[int((a - at) * SR) : int((b - at) * SR)]
    mref = rms_db(music[int(a * SR) : int(b * SR)])
    target = min(mref + rel_db, cap_db)
    g = 10 ** ((target - rms_db(core)) / 20)
    i = int(at * SR)
    eng[i : i + n] += x * g
    LOG.append((name, at, round(mref, 1), round(target, 1)))


# 3.0-8.0 the car reveal: a pass-by in the quiet intro
lay(eng_pass(3.2, 8000, 10200, d=6.0, v=68, shift=0.62, peak=0.5, seed=11), 5.15 - 1.6, -6.0, "reveal pass", win=(4.4, 5.9), cap_db=-30)
# 11.2-15.0 the trumpets: the engine cranks, catches, blips, idles (the music has gone quiet after its swell)
lay(crank_start(3.8), 11.2, -4.0, "crank start", 0.05, 0.8, win=(12.5, 14.0), cap_db=-29)
# 15.3-19.8 bullet time: a slow-motion pass, low and dark
lay(eng_pass(4.1, 3200, 3900, d=9.0, v=30, left_to_right=False, peak=0.6, seed=13, bright=0.6), 15.3, -7.0, "slow pass", 0.8, 0.6, win=(16.8, 18.6), cap_db=-30)
# 21.9-24.6 the launch, cut clean at 24.6 where the music hits
n_ = int(2.7 * SR)
tt_ = np.arange(n_) / SR
rpm_ = 4300 + 8500 * (tt_ / 2.7) ** 1.4
rpm_ -= 1500 * np.clip((tt_ - 1.55) / 0.05, 0, 1) * np.exp(-np.maximum(tt_ - 1.55, 0) / 0.25)
lay(eng_rev(rpm_, np.clip(0.4 + tt_ / 1.5, 0, 1), seed=14), 21.9, -10.0, "launch", 0.6, 0.03, win=(23.2, 24.5))
# 25-38 the pistons: a quiet running engine on the engine shots only
for a, b, sd in ((25.0, 29.6, 15), (31.0, 34.4, 16), (36.3, 38.0, 17)):
    lay(eng_bed(b - a, 3300, seed=sd), a, -15.0, f"pistons {a}", 0.25, 0.3)
# 29.6-31.0 the car shot
lay(eng_pass(1.9, 9000, 10600, d=5.5, v=80, peak=0.42, seed=18), 30.3 - 0.8, -9.0, "car pass", win=(29.9, 30.7))
# 34.4-36.3 the score's breath: the car roars through the gap into the car shot
lay(eng_pass(2.2, 9400, 11200, d=4.5, v=84, left_to_right=False, peak=0.32, seed=19), 34.4, -6.0, "gap pass", 0.12, 0.5,
    win=(34.4, 35.6), cap_db=-24)
# 38-44.6 the hero: the engine revving under the theme
n_ = int(6.6 * SR)
tt_ = np.arange(n_) / SR
rpm_ = 6600 + 1300 * np.sin(2 * np.pi * tt_ / 3.2 - 1.0) + 2200 * (tt_ / 6.6) ** 2
lay(eng_rev(rpm_, 0.7, seed=20), 38.0, -13.0, "hero rev", 1.0, 0.4)
# 44.9 the title: a last scream past the camera, landing with the music's hit
lay(eng_pass(1.9, 11400, 12800, d=4.0, v=95, peak=0.6, seed=21), 44.86 - 1.14, -14.0, "title scream", 0.3, 0.5, win=(44.3, 45.2))



def air_rush(dur, peak=0.92, seed=31):
    """a rising rush of air that peaks just before the cut, then cuts off: the 'zoom'"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    k = t / dur
    nz = np.random.default_rng(seed).standard_normal(n)
    lo, hi = lp(nz, 700, hp=120), lp(nz, 2400, hp=500)
    e = np.where(k < peak, (k / peak) ** 2.6, np.clip((1 - k) / (1 - peak), 0, 1) ** 0.6)
    x = lo * (1 - e) * 0.5 + hi * e
    pan = -0.7 + 1.4 * k
    x = x * e
    return np.stack([x * np.sqrt((1 - pan) / 2) * 1.41, x * np.sqrt((1 + pan) / 2) * 1.41], 1)


def impact(dur=3.5, seed=33):
    """a deep, rounded impact for the card: a falling sub, a dark thud, no crack"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 30 + 34 * np.exp(-t / 0.22)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 1.4) * np.minimum(1, t / 0.006)
    thud = lp(np.random.default_rng(seed).standard_normal(n), 300) * np.exp(-t / 0.16) * np.minimum(1, t / 0.008) * 2.0
    return st(sub + thud)


def put_abs(x, at, db, core=None):
    a, b = core if core else (0, len(x) / SR)
    g = 10 ** ((db - rms_db(x[int(a * SR) : int(b * SR)])) / 20)
    i = int(at * SR)
    eng[i : i + len(x)] += x * g
    LOG.append(("zoom part", at, 0.0, db))


put_abs(air_rush(0.85), 49.2, -17.0, core=(0.55, 0.8))
zoom = eng_pass(1.25, 11800, 13200, d=3.0, v=115, peak=0.62, seed=23)
zoom = lp(zoom, 2200)  # round off its 2-8 kHz edge: a whoosh, not a scream
zoom *= np.minimum(1, (len(zoom) / SR - np.arange(len(zoom)) / SR) / 0.25)[:, None]
put_abs(zoom, 50.0 - 0.775, -15.5, core=(0.6, 0.85))
put_abs(impact(), 50.0, -17.0, core=(0.0, 0.4))
eng = hall(eng[:N], 1.2, 0.14, 3500, seed=9)
for row in LOG:
    print("  %-14s at %5.2f  music %6.1f dB  engine %6.1f dB" % row)

# ---------------------------------------------------------------- master: gentle, -14.5 LUFS, true peak under -1.5
mix = music + eng
mix = mix / np.abs(mix).max() * 0.95
wav = os.path.join(TMP, "final-mix.wav")
w = wave.open(wav, "wb")
w.setnchannels(2)
w.setsampwidth(2)
w.setframerate(SR)
w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
w.close()
meas = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
I = float([l for l in meas.splitlines() if l.strip().startswith("I:")][-1].split()[1])
gain = -14.5 - I
master = os.path.join(TMP, "final-master.wav")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-af",
                f"volume={gain:.2f}dB,alimiter=limit=0.79:attack=4:release=150:level=false,lowpass=f=17000:p=2", "-ar", str(SR), master], check=True)

# the picture: hold the last frame 3 s so the score can finish
# the card is at full brightness until ~54.77 (it fades after): hold a full frame from 54.6, then fade all to black
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", PICT, "-i", master, "-map", "0:v", "-map", "1:a",
                "-vf", "trim=0:54.6,setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration=3.4,fade=t=out:st=56.2:d=1.8", "-c:v", "libx264", "-preset", "slow", "-crf", "20",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-t", str(DUR), "-movflags", "+faststart", OUT], check=True)
print("wrote", OUT)
