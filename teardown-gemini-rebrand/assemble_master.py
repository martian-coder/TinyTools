"""Cut the cleaned Gemini clips into one continuous BYTEFLARE V12 teardown (picture + clip SFX).

Gemini's "extend" feature means the long clips contain the earlier ones, so the edit takes each
moment once:

  1  G  0.00- 9.60   car reveal, cover lifts, engine fires (flames)
  2  A  0.00-30.90   engine in chassis, cover off, engine out, intake air, valvetrain
  3  D 30.90-40.00   block opens: pistons and rods (D's branch; A and D are identical up to 31 s)
  4  A 33.00-41.00   oil system and combustion (A's branch)        ~ crossfade into
  5  C  0.00-30.90   firing, exhaust, oil loop, crank torsion, flywheel, gearbox, driveshafts, radiators
  6  E 30.90-39.95   coolant flow (E's branch)                       ~ short dissolve into
  7  J 32.00-41.00   airflow through the radiators (J's branch)      ~ crossfade, then dip to black into
  8  G  4.00-0.00    the intro played in reverse: the bodywork drops back onto the same car
  9  hold            slow push-in on the finished car with the BYTEFLARE end card

The end branches C/F (modern car with real tyre branding, different livery) are not used.
Clips C/E/J come from a second generation chain that is greener/cooler; they get a colour match.

Sound: the clips' own generated SFX, cut with the picture in numpy (pre-lap tails across cuts so
nothing drops to silence, de-click at joins). The reversed shot gets forward sound plus a soft
"panels seat" thud, an end sting plays under the card, then a two-pass linear loudnorm to -18 LUFS
makes it a bed for narration. The bed is also saved as <out>-sfx-bed.flac, and the cut list as
<out>-edl.json.

usage: python3 assemble_master.py <clean clip dir> <out.mp4> [scratch dir]
"""

import json
import os
import subprocess
import sys

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

CL, OUT = sys.argv[1:3]
TMP = sys.argv[3] if len(sys.argv) > 3 else os.path.dirname(os.path.abspath(OUT))
os.makedirs(TMP, exist_ok=True)
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
RED = (227, 23, 44)
W, H, FPS, SR = 1920, 1080, 24, 48000
HOLD = 4.6
CHAIN2 = "colorchannelmixer=rr=1.051:gg=0.984:bb=0.963"

# (clip, in, out, reverse, grade, transition INTO this segment, duration)
SEG = [
    ("G", 0.00, 9.60, False, "", None, 0),
    ("A", 0.00, 30.90, False, "", "cut", 0),
    ("D", 30.90, 40.00, False, "", "cut", 0),
    ("A", 33.00, 41.00, False, "", "cut", 0),
    ("C", 0.00, 30.90, False, CHAIN2, "fade", 0.6),
    ("E", 30.90, 39.95, False, CHAIN2, "fade", 0.25),
    ("J", 32.00, 41.00, False, CHAIN2, "fade", 0.4),
    ("G", 0.00, 4.00, True, "", "dip", 0.4),
    ("HOLD", 0.0, HOLD, False, "", "cut", 0),
]


def clip(c):
    return os.path.join(CL, f"{c}.mp4")


def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                capture_output=True, text=True).stdout)


# ---------------- end hold: slow push-in on the clean first frame of G, rendered with sub-pixel warps
hold_mp4 = os.path.join(TMP, "hold.mp4")
cap = cv2.VideoCapture(clip("G"))
ok, f0 = cap.read()
nh = int(round(HOLD * FPS))
enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                        "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "10", "-pix_fmt", "yuv420p", hold_mp4],
                       stdin=subprocess.PIPE)
rng = np.random.default_rng(7)
h0, w0 = f0.shape[:2]
for k in range(nh):
    u = k / max(1, nh - 1)
    z = 1.0 + 0.035 * (1 - (1 - u) ** 2)  # ease-out push of 3.5 %
    s = W / w0 * z
    cx, cy = w0 / 2, h0 / 2
    M = np.float32([[s, 0, W / 2 - s * cx], [0, s, H / 2 - s * cy]])
    fr = cv2.warpAffine(f0, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
    fr = np.clip(fr.astype(np.float32) + rng.normal(0, 1.6, (H, W, 1)), 0, 255).astype(np.uint8)  # live grain
    enc.stdin.write(fr.tobytes())
enc.stdin.close()
enc.wait()


# ---------------- graphics
def png_text(path, word, size, track, fill, pad=8):
    f = ImageFont.truetype(FONT, size)
    ws = [f.getbbox(c)[2] for c in word]
    w = int(sum(ws) + track * (len(word) - 1) + 2 * pad)
    h = int(size * 1.35 + 2 * pad)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = pad
    for c, w_ in zip(word, ws):
        d.text((x, pad), c, font=f, fill=fill)
        x += w_ + track
    im.save(path)
    return im


wm = os.path.join(TMP, "wm-1080.png")
png_text(wm, "BYTEFLARE", 34, 6, RED + (225,))
card = os.path.join(TMP, "endcard.png")
im = png_text(card, "BYTEFLARE", 104, 16, (240, 240, 240, 255), pad=10)
cw, ch = im.size
bb = im.getbbox()  # actual ink extent, so the slash is centred under the letters
big = Image.new("RGBA", (cw, ch + 40), (0, 0, 0, 0))
big.paste(im, (0, 0))
d = ImageDraw.Draw(big)
l, r = bb[0] + 4, bb[2] - 4
d.polygon([(l + 10, ch + 6), (r, ch + 6), (r - 10, ch + 18), (l, ch + 18)], fill=RED + (255,))
big.save(card)

# ---------------- picture
fl = []
LOOK = f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.45:5:5:0,eq=contrast=1.04:saturation=1.04,format=yuv420p"
inputs = []
for n, (c, a, b, rev, grade, tr, td) in enumerate(SEG):
    inputs.append(hold_mp4 if c == "HOLD" else clip(c))
    v = f"[{n}:v]trim={a}:{b},setpts=PTS-STARTPTS"
    if rev:
        v += ",reverse"
    if c == "HOLD":
        v += f",fps={FPS},unsharp=5:5:0.45:5:5:0,eq=contrast=1.04:saturation=1.04,format=yuv420p"
    else:
        v += f",fps={FPS},{LOOK}"
    if grade:
        v += "," + grade
    if tr == "dip":
        v += f",fade=t=in:st=0:d={td}"
    fl.append(f"{v},settb=1/{FPS}[v{n}]")

cur = "[v0]"
length = SEG[0][2] - SEG[0][1]
starts = [0.0]
for n in range(1, len(SEG)):
    c, a, b, rev, grade, tr, td = SEG[n]
    d_ = b - a
    if tr in ("cut", "dip"):
        src = cur
        if tr == "dip":
            fl.append(f"{cur}fade=t=out:st={length - td:.4f}:d={td}[pre{n}]")
            src = f"[pre{n}]"
        fl.append(f"{src}[v{n}]concat=n=2:v=1:a=0,settb=1/{FPS}[cv{n}]")
        starts.append(length)
        length += d_
    else:
        off = length - td
        fl.append(f"{cur}[v{n}]xfade=transition=fade:duration={td}:offset={off:.4f}[cv{n}]")
        starts.append(off)
        length += d_ - td
    cur = f"[cv{n}]"
TOTAL = length
hold_start = starts[-1]

wi, ci = len(SEG), len(SEG) + 1
fl.append(f"[{wi}:v]format=rgba,fade=t=out:st={hold_start + 0.2:.3f}:d=0.6:alpha=1[wm]")
fl.append(f"{cur}[wm]overlay=W-w-48:40:shortest=0[w]")
fl.append(f"[{ci}:v]format=rgba,fade=t=in:st={hold_start + 0.7:.3f}:d=1.0:alpha=1[card]")
fl.append(f"[w][card]overlay=(W-w)/2:H-h-120:enable='gte(t,{hold_start + 0.7:.3f})',"
          f"fade=t=out:st={TOTAL - 0.9:.3f}:d=0.9[vo]")


# ---------------- sound (numpy)
def load_audio(p, a, b):
    """stereo float32 of p between a and b seconds; zero-padded past the end"""
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.4f}", "-i", p, "-t", f"{b - a:.4f}",
                          "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(out, np.float32).reshape(-1, 2).copy()
    need = int(round((b - a) * SR))
    if len(x) < need:
        x = np.vstack([x, np.zeros((need - len(x), 2), np.float32)])
    return x[:need]


def declick(x, k=16.0):
    """duck isolated sample jumps (ticks) that stand far above the local level"""
    dx = np.abs(np.diff(x.mean(1)))
    if len(dx) < 4000:
        return x
    loc = np.convolve(dx, np.ones(960) / 960, mode="same") + 1e-6
    for h in np.where(dx > k * loc)[0]:
        lo, hi = max(0, h - 240), min(len(x), h + 240)
        x[lo:hi] *= (1 - 0.9 * np.hanning(hi - lo))[:, None]
    return x


bed = np.zeros((int(round((TOTAL + 1) * SR)), 2), np.float32)
TAIL = 0.35  # pre-lap: the outgoing shot's sound rings on briefly under the next one
for n, (c, a, b, rev, grade, tr, td) in enumerate(SEG):
    if c == "HOLD":
        continue
    p = clip(c)
    nxt = SEG[n + 1] if n + 1 < len(SEG) else None
    if rev:
        x = load_audio(p, a, b) * 0.8  # forward sound for the reversed shot: no backwards "suck"
        tail = 0.0
    else:
        tail = TAIL if nxt and nxt[5] in ("cut", "dip") else (nxt[6] if nxt and nxt[5] == "fade" else 0.0)
        tail = min(tail, max(0.0, dur(p) - b))
        x = load_audio(p, a, b + tail)
    body = int(round((b - a) * SR))
    env = np.ones(len(x), np.float32)
    fi = int(0.04 * SR) if tr in (None, "cut", "dip") else int(td * SR)
    env[:fi] = np.sin(np.linspace(0, np.pi / 2, fi)) ** 2
    if len(x) > body:
        env[body:] = np.cos(np.linspace(0, np.pi / 2, len(x) - body)) ** 2
    else:
        k = int(0.03 * SR)
        env[-k:] *= np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    x = declick(x * env[:, None])
    i0 = int(round(starts[n] * SR))
    bed[i0:i0 + len(x)] += x[: len(bed) - i0]


def tone_env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(t / attack, 1.0) * np.exp(-t / decay)


def lp(x, fc):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / np.sqrt(1 + (f / fc) ** 4), len(x))


rng = np.random.default_rng(3)
# soft carbon "seat" when the bodywork lands at the end of the reversed shot (G's first 0.8 s is still)
seat_t = starts[-2] + (4.0 - 0.8)
n = int(0.9 * SR)
th = lp(rng.normal(0, 1, n), 380) * tone_env(n, 0.004, 0.09) * 0.9 + np.sin(2 * np.pi * 62 * np.arange(n) / SR) * tone_env(n, 0.006, 0.16) * 0.5
i0 = int(seat_t * SR)
bed[i0:i0 + n] += np.stack([th, th], 1).astype(np.float32) * 0.35
# end sting under the card: sub swell + low tanh chord + dark noise breath, long tail
st0 = hold_start - 0.15  # swell starts as the bodywork settles, so there is no gap before the card
n = int((TOTAL - st0 + 0.5) * SR)
t = np.arange(n) / SR
sub = np.sin(2 * np.pi * (41 + 3 * np.exp(-t / 0.4)) * t) * tone_env(n, 0.02, 1.6)
chord = sum(np.tanh(2.2 * np.sin(2 * np.pi * f * t + ph)) for f, ph in ((55, 0), (82.4, 1.1), (110, 2.0), (164.8, 0.4))) / 4
chord = lp(chord * tone_env(n, 0.35, 2.2), 1400)
breath = lp(rng.normal(0, 1, n), 900) * tone_env(n, 0.6, 1.8) * 0.25
sting = 0.55 * sub + 0.32 * chord + breath
st = np.stack([sting + 0.08 * np.roll(sting, int(0.013 * SR)), sting + 0.08 * np.roll(sting, int(0.019 * SR))], 1)
i0 = int(st0 * SR)
bed[i0:i0 + n] += st.astype(np.float32)[: len(bed) - i0] * 0.42
e0, e1 = int((TOTAL - 1.2) * SR), int(TOTAL * SR)
bed[e0:e1] *= np.linspace(1, 0, e1 - e0)[:, None] ** 1.5
bed = bed[: int(TOTAL * SR)]
bed /= max(1e-6, np.abs(bed).max()) / 0.9
raw = os.path.join(TMP, "bed-raw.wav")
sf.write(raw, bed, SR, subtype="FLOAT")

# two-pass linear loudnorm to -18 LUFS (bed level, leaves room for narration)
LN = "loudnorm=I=-18:TP=-2:LRA=14"
meas = subprocess.run(["ffmpeg", "-hide_banner", "-i", raw, "-af", LN + ":print_format=json", "-f", "null", "-"],
                      capture_output=True, text=True).stderr
m = json.loads(meas[meas.rindex("{"):])
LN2 = (f"{LN}:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
       f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}")
bedwav = os.path.join(TMP, "bed.wav")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", LN2 + f",aresample={SR},lowpass=f=17000,alimiter=limit=0.79:level=false",
                "-ar", str(SR), bedwav], check=True)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", bedwav, "-c:a", "flac", os.path.splitext(OUT)[0] + "-sfx-bed.flac"], check=True)

cmd = ["ffmpeg", "-y", "-v", "error"]
for p in inputs:
    cmd += ["-i", p]
cmd += ["-loop", "1", "-i", wm, "-loop", "1", "-i", card, "-i", bedwav]
cmd += ["-filter_complex", ";".join(fl), "-map", "[vo]", "-map", f"{len(SEG) + 2}:a", "-t", f"{TOTAL:.3f}",
        "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", OUT]
subprocess.run(cmd, check=True)
with open(os.path.splitext(OUT)[0] + "-edl.json", "w") as f:
    json.dump({"total": round(TOTAL, 3), "segments": [{"clip": s[0], "in": s[1], "out": s[2], "reverse": s[3], "starts_at": round(t, 3)}
                                                     for s, t in zip(SEG, starts)]}, f, indent=1)
print("wrote %s  %.2f s (hold/end card from %.2f s)" % (OUT, TOTAL, hold_start))
