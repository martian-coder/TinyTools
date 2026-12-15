"""Join the Short: main film 0-88 s, the single-cylinder spin-up, the all-twelve scene, main film 88-110 s.
Video chunks are concatenated without re-encoding; the engine audio is cut at the same points, joined with 8 ms
edge fades (no clicks), loudness-normalised to -14 LUFS and muxed.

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
FIXED = {4, 5, 6, 8, 9}  # chunks re-rendered after the frame review (slower camera keys, raised rpm readout)
def chunk(k):
    return f"short-v2-c{k}.mp4" if k in FIXED and os.environ.get("USE_V2", "1") == "1" else f"short-c{k}.mp4"
VIDEO = [chunk(k) for k in range(8)] + ["crank-a.mp4", "crank-b.mp4", "twelve-a.mp4", "twelve-b.mp4", chunk(8), chunk(9)]


def read(name):
    with wave.open(os.path.join(OUT, name)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float).reshape(-1, 2) / 32767
    return x


def edge(x, ms=8):
    n = int(SR * ms / 1000)
    r = np.linspace(0, 1, n)[:, None]
    x = x.copy()
    x[:n] *= r
    x[-n:] *= r[::-1]
    return x


main = read("engine-raw.wav")
cut = 88 * SR
parts = [main[:cut], read("crank-raw.wav")[: 24 * SR], read("twelve-raw.wav")[: 20 * SR], main[cut : 110 * SR]]
audio = np.concatenate([edge(p) for p in parts])
audio /= np.abs(audio).max() * 1.05
raw = os.path.join(OUT, "final-raw.wav")
with wave.open(raw, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((audio * 32767).astype("<i2").tobytes())
norm = os.path.join(OUT, "final-audio.wav")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", norm], check=True)

lst = os.path.join(OUT, "concat.txt")
with open(lst, "w") as f:
    for v in VIDEO:
        f.write(f"file '{os.path.join(OUT, v)}'\n")
silent = os.path.join(OUT, "final-silent.mp4")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent], check=True)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", norm, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", FINAL], check=True)
print("wrote", FINAL, f"{len(audio) / SR:.2f}s audio")
