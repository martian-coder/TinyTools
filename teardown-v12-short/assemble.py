"""Join the Short: main film 0-88 s, the single-cylinder spin-up, the all-twelve scene, main film 88-110 s.

Picture: the v3-* segments (rendered at 900x1600) are concatenated and scaled to 1080x1920 in one encode.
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
# the main film in 5.5 s pieces (m00-m15 = 0-88 s, m16-m19 = 88-110 s), the inserts in 6 s and 5 s pieces
VIDEO = [f"v3-m{k:02d}.mp4" for k in range(16)] + [f"v3-crank{k}.mp4" for k in range(4)] + [f"v3-twelve{k}.mp4" for k in range(4)] + [f"v3-m{k:02d}.mp4" for k in range(16, 20)]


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


# engine: main film gated stem (0-88, 88-110), the spin-up, the twelve scene, each matched to the main film's level
me = stereo(np.load(os.path.join(OUT, "main-engine.npy")).astype(float))
mfx = stereo(np.load(os.path.join(OUT, "main-fx.npy")).astype(float))
crank = fit(read("crank-raw.wav"), 24)
twelve = fit(read("twelve-raw.wav"), 20)
ref = loud(me)
crank *= 0.75 * ref / loud(crank)
twelve *= 0.85 * ref / loud(twelve)
eng = np.concatenate([edge(me[: 88 * SR]), edge(crank), edge(twelve), edge(me[88 * SR : 110 * SR])])
fx = np.concatenate([mfx[: 88 * SR], np.zeros((44 * SR, 2)), mfx[88 * SR : 110 * SR]])
music = fit(read("music.wav"), len(eng) / SR)

e = envelope(eng)
duck = 1 - 0.7 * np.clip(e / (np.percentile(e[e > 1e-4], 90) + 1e-9), 0, 1)
mix = 1.0 * eng + 0.8 * fx + 1.1 * music * duck[:, None]
mix /= np.abs(mix).max() * 1.05
raw = os.path.join(OUT, "final-raw-v3.wav")
with wave.open(raw, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
norm = os.path.join(OUT, "final-audio-v3.wav")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", norm], check=True)
if os.environ.get("AUDIO_ONLY"):
    sys.exit(print("wrote", norm))

lst = os.path.join(OUT, "concat-v3.txt")
with open(lst, "w") as f:
    for v in VIDEO:
        f.write(f"file '{os.path.join(OUT, v)}'\n")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", norm, "-map", "0:v", "-map", "1:a",
                "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", FINAL], check=True)
print("wrote", FINAL, f"{len(mix) / SR:.2f}s audio")
