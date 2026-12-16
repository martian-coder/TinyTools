"""Join the teaser: the twelve rendered pieces, upscaled to 1080x1920, a film finish (fine grain, a soft vignette, a
touch of contrast), the BYTEFLARE watermark top right, and the soundtrack normalised to -14 LUFS in one linear gain.

usage: python3 assemble.py <render dir> <soundtrack.wav> <out.mp4>
"""

import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

OUT, SND, FINAL = sys.argv[1:4]
TAG = os.environ.get("TAG", "tr")  # tr: the first cut, t2: the v2 cut
PIECES = [f"v4-{TAG}{a:02d}.mp4" for a in (0, 5, 10, 15, 20, 25, 29, 33, 37, 41, 45, 50)]

# the soundtrack: two-pass loudnorm, linear, so the drop keeps its full jump
norm = os.path.join(OUT, "trailer-audio.wav")
LN = "loudnorm=I=-14:TP=-1.5:LRA=14"
meas = subprocess.run(["ffmpeg", "-hide_banner", "-i", SND, "-af", LN + ":print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
m = json.loads(meas[meas.rindex("{") :])
LN2 = f"{LN}:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}"
# the 16 kHz low-pass and a light limiter keep AAC from overshooting on the sharp metal hits (raw AAC hit +1.9 dBTP)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", SND, "-af", LN2 + ",aresample=48000,lowpass=f=16000:p=2,alimiter=limit=0.5:attack=0.5:release=30:level=false",
                "-ar", "48000", norm], check=True)

font = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf" if os.path.exists("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf") else "/usr/share/fonts/opentype/inter/Inter-Bold.otf", 38)
word, track = "BYTEFLARE", 7
ws = [font.getbbox(ch)[2] for ch in word]
wm = Image.new("RGBA", (sum(ws) + track * (len(word) - 1) + 8, 56), (0, 0, 0, 0))
d = ImageDraw.Draw(wm)
x = 4
for ch, w_ in zip(word, ws):
    d.text((x, 4), ch, font=font, fill=(227, 23, 44, 225))
    x += w_ + track
wmp = os.path.join(OUT, "watermark-tr.png")
wm.save(wmp)

lst = os.path.join(OUT, "concat-trailer.txt")
with open(lst, "w") as f:
    for v in PIECES:
        f.write(f"file '{os.path.join(OUT, v)}'\n")
FILM = "scale=1080:1920:flags=lanczos,eq=contrast=1.06:saturation=1.05,vignette=angle=0.55,noise=c0s=4:c0f=t+u"
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", norm, "-i", wmp,
                "-filter_complex", f"[0:v]{FILM}[v];[v][2:v]overlay=W-w-52:132[o]", "-map", "[o]", "-map", "1:a",
                "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k",
                "-shortest", "-movflags", "+faststart", FINAL], check=True)
print("wrote", FINAL)
