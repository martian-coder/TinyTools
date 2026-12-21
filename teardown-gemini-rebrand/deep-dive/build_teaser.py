"""Cold-open teaser for the deep-dive: a fast, beat-cut montage of the film's best moments (about 36 s), letterboxed,
with three soft text beats and a closing title, on our own synthesised trailer music. Every frame goes through
build_v4's own decode + clean_frame, so the same paint-outs and branding apply as in the film.

usage: python3 build_teaser.py OUT.mp4      (writes OUT.mp4 with its sound, loudness-matched to the film)
"""
import sys, subprocess, numpy as np, cv2
OUT = sys.argv[1]
sys.argv = ["build_v4.py", OUT + ".dummy.mp4"]
import build_v4 as B
from PIL import Image, ImageDraw

FPS, W, H, SR = B.FPS, B.W, B.H, B.SR
P = {k: B.EDL[i][1] for k, i in (("N03", 0), ("N13", 57))}
V2 = B.V2
BEAT = 0.5                    # 120 bpm
SHOT = int(4 * BEAT * FPS)    # 48 frames: a cut every bar
XF = 4                        # short dissolve on each cut
# (source, t0, t1, interp): each plays over one bar
SHOTS = [
    (P["N03"], 2.40, 3.50, "mci"),     # the car in the dark garage
    (V2, 2.60, 3.80, "mci"),           # red laser lines split the car
    (V2, 8.00, 9.50, "blend"),         # flames
    (V2, 10.00, 11.60, "mci"),         # engine and gearbox lift out
    (B.V06, 13.00, 15.00, "mci"),      # the engine bay: the V12 (owner's stills)
    (B.V03, 8.00, 10.00, "mci"),       # intake lifted out on the laser lines
    (B.V01, 9.00, 11.00, "mci"),       # torn down
    (V2, 28.00, 29.40, "mci"),         # exhaust headers
    (V2, 43.00, 44.40, "mci"),         # valvetrain
    (V2, 58.00, 59.60, "blend"),       # firing order
    (V2, 67.00, 68.60, "mci"),         # crankshaft
    (V2, 92.00, 93.60, "mci"),         # cooling circuit
    (V2, 97.00, 98.60, "blend"),       # sound
    (B.V02, 6.00, 8.00, "mci"),        # two rows of six trumpets
    (V2, 106.00, 107.60, "mci"),       # back together
    (P["N13"], 3.50, 5.00, "blend"),   # out of the garage
]
TEXT = {2: "EVERY BOLT.", 6: "EVERY PISTON.", 10: "EVERY SECRET."}
TITLE_S = 4.5                 # closing title over black
BAR = 138                     # 2.39:1 letterbox

def text_layer(t):
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    f = B.font("Inter-SemiBold.otf", 58); w = B.text_w(d, t, f, 16)
    # soft dark glow behind the words so they read over any shot
    sc = np.zeros((H, W), np.float32); cv2.ellipse(sc, (W // 2, H // 2), (int(w * 0.75), 120), 0, 0, 360, 1, -1)
    sc = cv2.GaussianBlur(sc, (0, 0), 60) * 150
    arr = np.array(L); arr[..., 3] = sc.astype(np.uint8); L = Image.fromarray(arr); d = ImageDraw.Draw(L)
    B.track_text(d, ((W - w) / 2, H / 2 - 40), t, f, B.WH, 16)
    d.rectangle([W / 2 - 60, H / 2 + 42, W / 2 + 60, H / 2 + 44], fill=B.RED)
    return np.array(L)

def title_layer():
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    k = "BYTEFLARE RACING  |  ENGINEERING SPECIAL"; fk = B.font("Inter-SemiBold.otf", 26)
    B.track_text(d, ((W - B.text_w(d, k, fk, 6)) / 2, 380), k, fk, B.GOLD, 6)
    T = B.font("InterDisplay-Black.otf", 120)
    for y, t, c in ((430, "TWELVE CYLINDERS.", B.WH), (560, "ONE MACHINE.", B.RED)):
        B.track_text(d, ((W - B.text_w(d, t, T, 0)) / 2, y), t, T, c, 0)
    d.rectangle([W / 2 - 380, 712, W / 2 + 380, 714], fill=(120, 122, 126))
    s = "3.5L V12  •  13,000 RPM  •  820 HP"; fs = B.font("Inter-SemiBold.otf", 26)
    B.track_text(d, ((W - B.text_w(d, s, fs, 4)) / 2, 734), s, fs, B.WH, 4)
    return np.array(L)

def shot_frames(src, t0, t1, interp):
    sp = (t1 - t0) / (SHOT / FPS)
    out = []
    for j, fr in enumerate(B.decode(src, t0, t1 - t0, speed=sp, interp=interp)):
        fr = B.clean_frame(fr, src, t0 + j * sp / FPS)
        out.append(fr)
        if len(out) == SHOT: break
    while len(out) < SHOT: out.append(out[-1].copy())
    return out

def grade(fr, k, n):
    """gentle push-in across the shot and the letterbox"""
    s = 1.0 + 0.035 * k / n
    M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, s)
    fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    fr[:BAR] = 0; fr[H - BAR:] = 0
    B.put_wm(fr)   # the BYTEFLARE mark, top right, drawn last (the v2 master's own baked mark is under the bar)
    return fr

def main():
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", OUT + ".video.mp4"], stdin=subprocess.PIPE)
    tl = {i: text_layer(t) for i, t in TEXT.items()}
    prev_tail = None; nfr = 0
    for i, s in enumerate(SHOTS):
        fr_ = [grade(f, k, SHOT) for k, f in enumerate(shot_frames(*s))]
        if i == 0:   # out of black
            for k in range(12): fr_[k] = (fr_[k] * B.ease(k / 12)).astype(np.uint8)
        if prev_tail is not None:   # dissolve across the cut, with a slight lift of exposure on the beat
            for k in range(XF):
                a = (k + 1) / (XF + 1)
                fr_[k] = cv2.addWeighted(prev_tail[k], 1 - a, fr_[k], a, 0)
        for k in range(SHOT - (XF if i < len(SHOTS) - 1 else 0)):
            f = fr_[k]
            if k < 3 and i > 0: f = np.clip(f.astype(np.float32) * (1.18 - 0.06 * k), 0, 255).astype(np.uint8)
            if i in tl:
                t = k / FPS; a = B.ease((t - 0.15) / 0.35) * B.ease((SHOT / FPS - 0.15 - t) / 0.35)
                f = f.copy(); B.blend_rgba(f, tl[i], a)
            if i == len(SHOTS) - 1:   # last shot falls to black for the title
                f = (f * (1 - B.ease((k - SHOT + 14) / 14))).astype(np.uint8)
            enc.stdin.write(f.tobytes()); nfr += 1
        prev_tail = fr_[SHOT - XF:]
        print("shot", i, "done", flush=True)
    tit = title_layer(); n = int(TITLE_S * FPS)
    for k in range(n):
        t = k / FPS; f = np.zeros((H, W, 3), np.uint8)
        noise = np.random.default_rng(k).normal(0, 2.0, (H // 2, W // 2)).astype(np.float32)
        f = np.clip(f + cv2.resize(noise, (W, H))[:, :, None] + 6, 0, 255).astype(np.uint8)
        B.blend_rgba(f, tit, B.ease((t - 0.25) / 0.9) * B.ease((TITLE_S - 0.4 - t) / 0.8))
        enc.stdin.write(f.tobytes()); nfr += 1
    enc.stdin.close(); enc.wait()
    music(nfr / FPS)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", OUT + ".video.mp4", "-i", OUT + ".wav", "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", OUT], check=True)
    print("frames", nfr, "seconds %.2f" % (nfr / FPS))

def music(dur):
    """120 bpm trailer bed: pulse bass, kick on every beat, off-beat ticks, a whoosh into each cut, a riser into the
    title and a low sting under it. All synthesised here."""
    N = int((dur + 0.5) * SR); mix = np.zeros((N, 2), np.float32); rng = np.random.default_rng(11)
    t_end = len(SHOTS) * SHOT / FPS - (len(SHOTS) - 1) * XF / FPS   # where the title starts
    def put(x, t, g=1.0):
        i0 = int(t * SR); i1 = min(N, i0 + len(x))
        if i0 < N: mix[i0:i1] += x[:i1 - i0] * g
    def kick(g):
        tt = np.arange(int(0.45 * SR)) / SR
        f = 48 + 70 * np.exp(-tt * 30)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 7) * g
        return np.stack([s, s], 1).astype(np.float32)
    def tick(g):
        n = int(0.05 * SR); s = rng.normal(0, 1, n) * np.exp(-np.arange(n) / SR * 90)
        s = np.diff(np.concatenate([[0], s])) * g
        return np.stack([s * 0.9, s], 1).astype(np.float32)
    nb = int(t_end / BEAT)
    for b in range(nb):
        t = b * BEAT; ramp = 0.55 + 0.45 * b / nb
        put(kick(0.55 * ramp), t)
        put(tick(0.10 * ramp), t + BEAT / 2)
        # pulse bass: eighth notes, ducked by the kick
        for e in range(2):
            tt = np.arange(int(BEAT / 2 * SR)) / SR
            note = 41.2 if (b // 8) % 2 == 0 else 36.7
            s = np.tanh(2.2 * np.sin(2 * np.pi * note * tt)) * np.minimum(1, tt / 0.03) * np.exp(-tt * 3) * 0.16 * ramp
            put(np.stack([s, s], 1).astype(np.float32), t + e * BEAT / 2)
    for i in range(1, len(SHOTS)):
        tc = i * SHOT / FPS - i * XF / FPS
        w = B.whoosh(0.6, 0.9); put(w, tc - 0.45)
    # riser into the title, then sub hit + sting
    rl = 4.0; tt = np.arange(int(rl * SR)) / SR
    nz = rng.normal(0, 1, (len(tt), 2)).astype(np.float32)
    nz = B.lp(nz, 3000) * (tt / rl)[:, None] ** 2.5 * 0.22
    sw = np.sin(2 * np.pi * np.cumsum(80 + 320 * (tt / rl) ** 2) / SR) * (tt / rl) ** 2 * 0.08
    put(nz + np.stack([sw, sw], 1), t_end - rl)
    put(B.sub_hit(2.4, 40), t_end, 1.3); put(B.sting(TITLE_S), t_end, 0.9)
    put(B.drone(t_end + 1.5, 55), 0, 0.8)
    fo = int(0.8 * SR); mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
    fi = int(0.4 * SR); mix[:fi] *= np.linspace(0, 1, fi)[:, None]
    mix = mix[:int(dur * SR)]
    raw = OUT + ".raw.wav"; import soundfile as sf
    sf.write(raw, mix, SR, subtype="FLOAT")
    # loudness-match the film (about -15 LUFS integrated, true peak under -1.5 dBTP)
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", raw, "-af", "loudnorm=I=-15:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    import json; js = json.loads(r[r.rindex("{"):r.rindex("}") + 1])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af",
                    f"loudnorm=I=-15:TP=-1.5:LRA=9:measured_I={js['input_i']}:measured_TP={js['input_tp']}:measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:linear=true,aresample={SR}",
                    "-ar", str(SR), "-ac", "2", OUT + ".wav"], check=True)

if __name__ == "__main__":
    main()
