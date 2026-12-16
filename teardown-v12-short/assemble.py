"""Join the Short: the F1-car intro, main film 0-88 s, the single-cylinder spin-up, the all-twelve scene,
main film 88-110 s. Every join is a continuous shot (the scenes share one clock and camera), so it is a plain cut.

Picture: the v4-* segments (rendered at 900x1600) are concatenated, scaled to 1080x1920 and stamped with the
BYTEFLARE watermark (top right) in one encode.
Sound, three layers on the final cut:
- engine: heard only where the film shows the engine running (main film's gated stem, the spin-up, the twelve scene),
  each part matched in loudness;
- foley: the main film's clunks, whooshes and scrapes as the assemblies move;
- score (music.py), ducked under the engine so the engine always reads on top.

    python3 assemble.py <teardown-out dir> <final.mp4>
"""

import os
import subprocess
import sys
import wave

import numpy as np

OUT = sys.argv[1]
FINAL = sys.argv[2]
SR = 48000
V = os.environ.get("V", "v4")
# intro in 4 s pieces, the main film in 5.5 s pieces (m00-m15 = 0-88 s, m16-m19 = 88-110 s), spin-up 4 x 6.3 s,
# twelve 4 x 5.5 s
VIDEO = ([f"{V}-intro{k}.mp4" for k in range(3)] + [f"{V}-m{k:02d}.mp4" for k in range(16)] + [f"{V}-crank{k}.mp4" for k in range(4)]
         + [f"{V}-twelve{k}.mp4" for k in range(4)] + [f"{V}-m{k:02d}.mp4" for k in range(16, 20)])
INTRO, CRANK, TWELVE = 12.0, 25.2, 22.0


def read(name):
    with wave.open(os.path.join(OUT, name)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float).reshape(-1, 2) / 32767


def stereo(x):
    return np.stack([x, x], 1) if x.ndim == 1 else x


def fit(x, secs):
    n = int(secs * SR)
    x = stereo(x)[:n]
    return np.concatenate([x, np.zeros((n - len(x), 2))]) if len(x) < n else x


def edge(x, ms=8):
    n = int(SR * ms / 1000)
    r = np.linspace(0, 1, n)[:, None]
    x = x.copy()
    x[:n] *= r
    x[-n:] *= r[::-1]
    return x


def envelope(x, attack=0.03, release=0.45):
    """a peak follower on the mono sum, run at 1 kHz and held back up to the sample rate"""
    m = np.abs(x).mean(1)
    hop = SR // 1000
    m = m[: len(m) // hop * hop].reshape(-1, hop).max(1)
    a, r = np.exp(-1 / (attack * 1000)), np.exp(-1 / (release * 1000))
    e = np.zeros_like(m)
    z = 0.0
    for i, v in enumerate(m):
        z = a * z + (1 - a) * v if v > z else r * z + (1 - r) * v
        e[i] = z
    e = np.repeat(e, hop)
    return np.concatenate([e, np.full(len(x) - len(e), e[-1] if len(e) else 0)])


def loud(x):
    """RMS over the parts where the engine is actually running"""
    m = np.abs(x).mean(1)
    on = m > 0.1 * m.max()
    return np.sqrt((x[on] ** 2).mean())


def reverb(x, secs=0.9, mix=0.16, seed=3):
    """a short room on the engine bus: it puts the engine in a space instead of in your ear"""
    r = np.random.default_rng(seed)
    n = int(secs * SR)
    ir = r.standard_normal(n) * np.exp(-np.arange(n) / (secs / 6.9 * SR))
    ir /= np.sqrt((ir**2).sum())
    m = len(x) + n
    y = np.stack([np.fft.irfft(np.fft.rfft(x[:, c], m) * np.fft.rfft(np.roll(ir, 37 * c), m), m)[: len(x)] for c in (0, 1)], 1)
    return (1 - mix) * x + mix * y * 2.5


def soften(x, fc=9000):
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / np.sqrt(1 + (f / fc) ** 4)[:, None], len(x), axis=0)


# engine: silent in the intro, then the main film's gated stem (0-88, 88-110), the spin-up and the twelve scene,
# each matched to the main film's level
me = stereo(np.load(os.path.join(OUT, f"main4-engine.npy")).astype(float))
mfx = stereo(np.load(os.path.join(OUT, f"main4-fx.npy")).astype(float))
crank = fit(read("crank-raw-v4.wav"), CRANK)
twelve = fit(read("twelve-raw-v4.wav"), TWELVE)
ref = loud(me)
crank *= 0.75 * ref / loud(crank)
# the spin-up: a soft air swell under the dissolve (the crank is still stopped), and the starter lifted to sit
# just under idle, so the catch at 6.65 s is a step up rather than the engine arriving from nowhere
tc = np.arange(len(crank)) / SR
sm = lambda x: (lambda u: u * u * (3 - 2 * u))(np.clip(x, 0, 1))
crank *= (1 + 2.6 * sm((tc - 3.9) / 0.4) * (1 - sm((tc - 6.6) / 0.3)))[:, None]
rng = np.random.default_rng(7)
air = np.cumsum(rng.standard_normal(len(crank)))
air -= np.convolve(air, np.ones(2400) / 2400, mode="same")  # a 20 Hz high-pass: rushing air, no DC drift
air /= np.abs(air).max() + 1e-9
swell = sm(tc / 1.6) * (1 - sm((tc - 2.6) / 1.4))
crank += (0.5 * ref / (loud(air[:, None] * np.ones((1, 2))) + 1e-9)) * (air * swell)[:, None] * np.array([[0.9, 1.0]])
twelve *= 0.85 * ref / loud(twelve)
S = lambda a, b: slice(int(a * SR), int(b * SR))
eng = np.concatenate([np.zeros((int(INTRO * SR), 2)), edge(me[S(0, 88)]), edge(crank), edge(twelve), edge(me[S(88, 110)])])
eng = reverb(soften(eng))
fx = np.concatenate([0.65 * fit(read("intro-fx.wav"), INTRO), mfx[S(0, 88)], np.zeros((int((CRANK + TWELVE) * SR), 2)), mfx[S(88, 110)]])
n = min(len(eng), len(fx))
eng, fx = eng[:n], fx[:n]
music = fit(read("music-v4.wav"), n / SR)

n = len(music)
eng, fx = eng[:n], fx[:n]
e = envelope(eng)[:n]
# the score dips under the engine, but keeps half its level: it carries the film's drama the whole way
duck = 1 - 0.5 * np.clip(e / (np.percentile(e[e > 1e-4], 90) + 1e-9), 0, 1)
mix = 1.0 * eng + 0.9 * fx + 1.0 * music * duck[:, None]
mix /= np.abs(mix).max() * 1.05
raw = os.path.join(OUT, f"final-raw-{V}.wav")
with wave.open(raw, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
norm = os.path.join(OUT, f"final-audio-{V}.wav")
# two-pass, linear: one gain for the whole film, so the quiet build-ups stay quiet and the hits keep their shape
import json as _json
LN = "loudnorm=I=-14:TP=-1.5:LRA=14"
meas = subprocess.run(["ffmpeg", "-hide_banner", "-i", raw, "-af", LN + ":print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
m = _json.loads(meas[meas.rindex("{") :])
LN2 = f"{LN}:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}"
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", LN2, "-ar", "48000", norm], check=True)
if os.environ.get("AUDIO_ONLY"):
    sys.exit(print("wrote", norm))

# the watermark: BYTEFLARE, one word, letter-spaced, top right (clear of the caption block and the Shorts buttons)
from PIL import Image, ImageDraw, ImageFont

font = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf" if os.path.exists("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf") else "/usr/share/fonts/opentype/inter/Inter-Bold.otf", 38)
word, track = "BYTEFLARE", 7
ws = [font.getbbox(ch)[2] for ch in word]
wm = Image.new("RGBA", (sum(ws) + track * (len(word) - 1) + 8, 56), (0, 0, 0, 0))
d = ImageDraw.Draw(wm)
x = 4
for ch, w_ in zip(word, ws):
    d.text((x, 4), ch, font=font, fill=(227, 23, 44, 235))
    x += w_ + track
wmp = os.path.join(OUT, "watermark.png")
wm.save(wmp)

lst = os.path.join(OUT, f"concat-{V}.txt")
with open(lst, "w") as f:
    for v in VIDEO:
        f.write(f"file '{os.path.join(OUT, v)}'\n")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", norm, "-i", wmp,
                "-filter_complex", "[0:v]scale=1080:1920:flags=lanczos[v];[v][2:v]overlay=W-w-52:132[o]", "-map", "[o]", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", FINAL], check=True)
print("wrote", FINAL, f"{len(mix) / SR:.2f}s audio")
