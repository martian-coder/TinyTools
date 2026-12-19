"""Cut the cleaned Gemini clips into one continuous BYTEFLARE V12 teardown (picture + clip SFX).

Gemini's "extend" feature means the long clips contain the earlier ones, so the edit takes each
moment once:

  1  G  0.00- 9.60   car reveal, cover lifts, engine fires (flames)
  2  A  0.00-31.00   engine in chassis, cover off, engine out, intake air, valvetrain
  3  D 31.00-40.00   block opens: pistons and rods (D's branch)
  4  A 33.00-41.00   oil system and combustion (A's branch)        ~ crossfade into
  5  C  0.00-30.90   firing order, exhaust, oil loop, crank torsion, flywheel, gearbox, driveshafts, radiators
  6  E 30.90-39.95   coolant flow (E's branch)                       ~ crossfade into
  7  J 32.00-41.00   airflow through the radiators (J's branch)      ~ dip to black into
  8  G  4.00-0.00    the intro played in reverse: the bodywork drops back onto the same car
     + hold on the finished car with the BYTEFLARE end card

The end branches C/F (modern car with real tyre branding, different livery) are not used.

usage: python3 assemble_master.py <clean clip dir> <out.mp4> [scratch dir]
"""

import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

CL, OUT = sys.argv[1:3]
TMP = sys.argv[3] if len(sys.argv) > 3 else os.path.dirname(os.path.abspath(OUT))
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
RED = (227, 23, 44)
W, H, FPS = 1920, 1080, 24
HOLD = 5.0

# (clip, in, out, reverse, transition INTO this segment, transition duration)
SEG = [
    ("G", 0.00, 9.60, False, None, 0),
    ("A", 0.00, 31.00, False, "cut", 0),
    ("D", 31.00, 40.00, False, "cut", 0),
    ("A", 33.00, 41.00, False, "cut", 0),
    ("C", 0.00, 30.90, False, "fade", 0.6),
    ("E", 30.90, 39.95, False, "cut", 0),
    ("J", 32.00, 41.00, False, "fade", 0.4),
    ("G", 0.00, 4.00, True, "fadeblack", 0.8),
]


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
    return im.size


wm = os.path.join(TMP, "wm-1080.png")
wm_w, _ = png_text(wm, "BYTEFLARE", 34, 6, RED + (225,))
# end card: wordmark + red slash, as on the car decal
card = os.path.join(TMP, "endcard.png")
cw, ch = png_text(card, "BYTEFLARE", 104, 16, (240, 240, 240, 255), pad=10)
im = Image.open(card)
big = Image.new("RGBA", (cw, ch + 40), (0, 0, 0, 0))
big.paste(im, (0, 0))
d = ImageDraw.Draw(big)
u = cw / 112
d.polygon([(8 * u, ch + 6), (cw - 14 * u, ch + 6), (cw - 18 * u, ch + 18), (4 * u, ch + 18)], fill=RED + (255,))
big.save(card)

# ---- filter graph
fl = []
LOOK = (f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.45:5:5:0,"
        "eq=contrast=1.04:saturation=1.04,format=yuv420p")
for n, (c, a, b, rev, tr, td) in enumerate(SEG):
    i = n  # one input per segment (a filter input pad can only be used once)
    v = f"[{i}:v]trim={a}:{b},setpts=PTS-STARTPTS"
    au = f"[{i}:a]atrim={a}:{b},asetpts=PTS-STARTPTS"
    if rev:
        v += ",reverse"
        au += ",areverse"
    if n == len(SEG) - 1:
        v += f",tpad=stop_mode=clone:stop_duration={HOLD}"
        au += f",apad=pad_dur={HOLD}"
    d_ = b - a
    au += f",afade=t=in:d=0.02,afade=t=out:st={d_ + (HOLD if n == len(SEG) - 1 else 0) - 0.02}:d=0.02"
    fl.append(f"{v},fps={FPS},{LOOK},settb=1/{FPS}[v{n}]")
    fl.append(f"{au},aresample=48000,aformat=channel_layouts=stereo[a{n}]")

# chain segments
cur_v, cur_a = "[v0]", "[a0]"
length = SEG[0][2] - SEG[0][1]
for n in range(1, len(SEG)):
    c, a, b, rev, tr, td = SEG[n]
    d_ = (b - a) + (HOLD if n == len(SEG) - 1 else 0)
    if tr == "cut":
        fl.append(f"{cur_v}[v{n}]concat=n=2:v=1:a=0,settb=1/{FPS}[cv{n}]")
        fl.append(f"{cur_a}[a{n}]concat=n=2:v=0:a=1[ca{n}]")
        length += d_
    else:
        off = length - td
        fl.append(f"{cur_v}[v{n}]xfade=transition={tr}:duration={td}:offset={off:.4f}[cv{n}]")
        fl.append(f"{cur_a}[a{n}]acrossfade=d={td}:c1=tri:c2=tri[ca{n}]")
        length += d_ - td
    cur_v, cur_a = f"[cv{n}]", f"[ca{n}]"
TOTAL = length
hold_start = TOTAL - HOLD

# grain, watermark (hidden during the end card), end card, final fade
wi, ci = len(SEG), len(SEG) + 1
fl.append(f"{cur_v}null[g]")  # source footage already carries its own grain; added grain tripled the file size
fl.append(f"[{wi}:v]format=rgba[wm]")
fl.append(f"[g][wm]overlay=W-w-48:40:enable='lt(t,{hold_start + 0.6:.3f})'[w]")
fl.append(f"[{ci}:v]format=rgba,fade=t=in:st={hold_start + 0.9:.3f}:d=1.0:alpha=1[card]")
fl.append(f"[w][card]overlay=(W-w)/2:H-h-120:enable='gte(t,{hold_start + 0.9:.3f})',"
          f"fade=t=out:st={TOTAL - 1.0:.3f}:d=1.0[vo]")

# clip SFX bed: loudness-normalise and keep it modest under future narration
fl.append(f"{cur_a}afade=t=out:st={TOTAL - 1.5:.3f}:d=1.5,"
          "loudnorm=I=-18:TP=-2:LRA=11,aresample=48000,lowpass=f=17000,alimiter=limit=0.79:level=false[ao]")

cmd = ["ffmpeg", "-y", "-v", "error"]
for c, *_ in SEG:
    cmd += ["-i", os.path.join(CL, f"{c}.mp4")]
cmd += ["-loop", "1", "-i", wm, "-loop", "1", "-i", card]
cmd += ["-filter_complex", ";".join(fl), "-map", "[vo]", "-map", "[ao]", "-t", f"{TOTAL:.3f}",
        "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", OUT]
subprocess.run(cmd, check=True)
print("wrote %s  %.2f s (end card from %.2f s)" % (OUT, TOTAL, hold_start))
