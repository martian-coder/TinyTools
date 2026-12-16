"""Original race-commentary lines for the teaser's commentary 'remix', voiced with Kokoro-82M (Apache-2.0) voices.
No real commentator's voice is imitated and no broadcast audio is used: the lines are written here and spoken by
synthetic blends. Each line gets an 'era' finish later in the score (tape, 90s broadcast, modern), so together they
feel like a compilation across the decades.

usage: python3 commentary.py <kokoro dir> <out dir>      (writes cNN.wav, 48 kHz mono, trimmed)
"""

import os
import sys

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

KD, OUT = sys.argv[1:3]
os.makedirs(OUT, exist_ok=True)
k = Kokoro(os.path.join(KD, "kokoro-v1.0.onnx"), os.path.join(KD, "voices-v1.0.bin"))

# voices: original blends, several 'commentators'
VO = {
    "brit1": {"bm_george": 0.7, "bm_fable": 0.3},
    "brit2": {"bm_lewis": 0.75, "bm_daniel": 0.25},
    "brit3": {"bm_daniel": 0.6, "bm_george": 0.4},
    "amer1": {"am_michael": 0.7, "am_eric": 0.3},
    "amer2": {"am_adam": 0.6, "am_liam": 0.4},
}

LINES = {
    "c01": ("brit1", "And it's lights out, and away they go!", 1.12),
    "c02": ("brit2", "Here it comes!", 1.15),
    "c03": ("amer1", "Listen to that engine!", 1.12),
    "c04": ("brit3", "Side by side. Wheel to wheel.", 1.0),
    "c05": ("brit1", "Thirteen thousand revs!", 1.15),
    "c06": ("brit2", "And he's going for it!", 1.2),
    "c07": ("amer2", "What a move!", 1.18),
    "c08": ("brit1", "Into the lead!", 1.18),
    "c09": ("brit2", "Purple sector!", 1.15),
    "c10": ("brit3", "Unbelievable pace!", 1.12),
    "c11": ("amer1", "Pole position!", 1.15),
    "c12": ("brit1", "That's a new lap record!", 1.18),
    "c13": ("brit2", "Wheel to wheel!", 1.2),
    "c14": ("amer2", "Number one!", 1.12),
    "c15": ("brit1", "He's done it! He's done it!", 1.15),
    "c16": ("brit2", "World champion!", 1.08),
    "c17": ("brit3", "Chequered flag!", 1.12),
    "c18": ("amer1", "Top of the podium.", 1.0),
}

for cid, (vo, text, speed) in LINES.items():
    style = sum(w * k.get_voice_style(v) for v, w in VO[vo].items())
    a, sr = k.create(text, voice=style, speed=speed, lang="en-gb" if vo.startswith("brit") else "en-us")
    a = a.astype(np.float32)
    nz = np.where(np.abs(a) > 0.02 * np.abs(a).max())[0]
    a = a[max(0, nz[0] - 240) : nz[-1] + 1200]
    # 24 kHz -> 48 kHz (linear is fine: the era filters roll the top off anyway)
    t = np.arange(len(a) * 2) / 2
    b = np.interp(t, np.arange(len(a)), a)
    b /= np.abs(b).max()
    sf.write(os.path.join(OUT, cid + ".wav"), (b * 0.9).astype(np.float32), 48000, subtype="PCM_16")
    print(cid, vo, round(len(b) / 48000, 2), "s", text)
