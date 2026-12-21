# QC REPORT: deep-v4b.mp4 (v4h, laser teardown moved to the start)

Timecodes are mm:ss.hh (hundredths of a second) at 24 fps. Frame numbers are 0-based. `H/` = /tmp/claude-0/s/199483887476/scratchpad/verify-v4h/

## Files
- Master: /tmp/claude-0/s/199483887476/scratchpad/deep/v4b/deep-v4b.mp4. H.264 1920x1080 24 fps, **18,534 frames, 772.25 s**. AAC 48 kHz stereo, 772.25 s. 589.5 MB.
- Phone: /tmp/claude-0/s/199483887476/scratchpad/deep/v4b/phone.mp4. 1280x720 24 fps, 18,534 frames, 772.25 s, **97.19 MB (under 100 MB)**.
- Reference: prev_order/deep-v4b.mp4 (18,443 frames), checked in verify-v4g.
- EDL: build_v4.py (60 items, 20-frame dissolves). Printed timeline: H/edl.txt.

## Method
- **Whole-film decode** of the new and previous cuts to 480x270 grey (H/m.gray.npy, H/o.gray.npy). Per frame: mean, global diff, and a block isolated-change "toggle" score (min(|t-1|,|t+1|) - |t+1 - t-1|, 15 px blocks) plus tile-diff max (H/m.metrics.npy, H/tools/scan.py).
- **Frame alignment** of every new frame to the previous cut (32x18 thumbnails, nearest match). This proves the order, that nothing repeats, and which frames are new (H/match.npy).
- **Block diff new vs previous** on every aligned frame (H/newold_blk.npy).
- **0.5 s samples** of the whole film (1,545 frames, H/s/), in 32 contact sheets (H/sheets/sh00-31.jpg).
- **Every frame, full resolution**, at all new transitions, the flames clip, the chassis paint-out f4872-5112, and the lower-left/roundel area f5112-5312, new vs old side by side (H/fr/n, H/fr/o). Crop tool: H/tools/crop.py.
- **Watermark and bottom-right sparkle scan** on every 0.5 s sample (H/wm.log).
- **Audio:**
  - EBU R128 with true peak on both files (H/eb_master.txt, H/eb_master_v.txt, H/eb_phone.txt).
  - Short-term and momentary loudness curves.
  - Ducking measured per EDL item.
  - Sample peak.
  - 100 ms silence scan.
  - Second-difference click detector.
- **Full decode error check** of phone video and master audio: clean.

## 1. Structure: PASS
- **Frame count and duration:** 18,534 frames = 772.25 s, which matches the EDL total. Audio is 772.25 s, so the lengths match.
- **A/V sync:** the audio is built per item from the same start frames. Level changes line up with the dissolves (see 7).
- **Black frames:** only f0-14 (fade up from black) and f18529-18533 (final fade). Both intended.
- **Frozen frames:** none in clips. Repeated frames happen only inside the explainer backgrounds, which play at 0.036-0.07x with frame blending. The longest run is f13462-13485 (09:20.92-09:21.88, 1.0 s, "The carbon clutch"). This is the accepted "slow explainer backgrounds" limit and is identical to the previous cut.
- **Order matches the EDL** (alignment to the previous cut):
  - f0-359: identical to the previous cut (garage entry and title).
  - **f373-1950:** laser block items 3-6 (previous f3771-5348).
  - **f1951-2053:** restored flames clip V2 8.00-9.56. New material, not in the previous cut.
  - f2054-3287: items 8-10 (previous f5361-6594).
  - **f3300-6684:** garage explainer, walk-around and teardown, items 11-21 (previous f373-3757, now +2,927 frames = +2:01.96).
  - f6699-18533: Chapter Two to the end (previous +91 frames = the flames clip minus one dissolve).
- **Nothing repeats and nothing is missing.** Every previous frame maps to exactly one new frame. The only unmatched frames are the new dissolves. The V2 0-20.5 s laser material appears only once (f357-3303).
- **Laser teardown complete near the start:**
  - The Chapter One card is at 00:15.0-00:21.5.
  - The laser lines split the car at 00:22-00:27.
  - Explainers follow at 00:26.8-01:21.
  - The flames clip runs 01:21.1-01:25.7 and the engine glows.
  - ENGINE + GEARBOX lift-out runs 01:24.9-01:40.
  - The "Engine as the chassis" explainer and the lift tail run up to 02:17.5.

## 2. Every scene: PASS
- **Contact sheets:** reviewed at 0.5 s steps (H/sheets/).
- **Toggle scan:**
  - The top 60 isolated-change hits in the whole film all score the same on the previous cut (±0.6). They are HUD digits, coil smoke and source motion, cleared in earlier rounds.
  - **No frame is worse than the previous cut by more than 2**, anywhere.
  - Tile-diff max shows no macroblock spike. Global diff never exceeds 3.4 (no flash or jump).
- **Block diff new vs previous:** every aligned frame is identical at encode level (block max ≤ 3), apart from:
  - the new dissolves (f358-375, f1948-1950, f2054-2056, f3285-3302, f6683-6700);
  - **f4940 and f4944**, the two chassis frames that were fixed (below).
- **Chassis lettering paint-out (item 15, K 21.85-22.10 s) = f4925-4966, 03:25.21-03:26.92: FIXED, PASS.**
  - Every frame was checked at 1.5x with gain 1.6, next to the previous render. In the chassis box x 420-720, y 560-700:
    - 0 white pixels (>150) on every frame from f4920;
    - 0 yellow pixels from f4915;
    - region mean falls smoothly (19.6 to 17.6);
    - frame-to-frame diff 0.6-1.9, with no alternation.
  - Previous f2013/f2017 = new **f4940 / f4944**. The shield fragments and the full "BHTenCarre" lettering plus the yellow-green sliver are gone. The plate is steady and the bracket highlight stays sharp, with no smear.
  - The phone version is also clean on f4934-4948.
  - Evidence: H/z/chassis_a.jpg, H/z/chassis_b.jpg (left new, right old), H/z/phone_chassis.jpg.
- **Flames clip f1947-2057, every frame:**
  - No glitch, logo or sparkle.
  - The bodywork BYTEFLARE decal is whole.
  - The red rear rain light at 01:24.8-01:25.1 is part of the source.
  - Blend-interpolated in-between frames (for example f2011) show a soft double image of the wheels and headers. That is the same accepted blend look used elsewhere. At 1x it reads as motion softness (H/z/flames_2010_2011.jpg).
- **Real logos:** none found.
- **Gemini sparkle:** none. The bottom-right bright hits at 07:58-08:37 and 12:38-12:45 are the HUD readout (same as v4g, shifted by +3.8 s).

## 3. Every transition: PASS
All 59 item boundaries are 20-frame dissolves (opening: fade from black over 30 frames). No hard cut, flash or one-frame glitch. Global diff stays at or below 3.4 at every boundary.
- **Title to Chapter One to laser (f357-376, 00:14.88-00:15.67).** A clean dissolve from the garage car to the studio car, with the watermark fading back in (H/z/tr_title_ch1.jpg). The CHAPTER ONE "The Teardown" card fades in at 00:16.1 and out by 00:21.5 (H/z/ch1_card_f432.jpg).
- **"Twelve cylinders" explainer to flames (f1947-1966).** The panel fades off and the flames shot is matched in angle (H/z/tr_expl_flames.jpg).
- **Flames to engine lift (f2038-2057).** A dissolve across the master's own cut at 9.60 s, with a brief double exposure of bodywork height. Smooth (H/z/tr_flames_lift.jpg).
- **Laser block to garage explainer (f3284-3303, 02:16.83-02:17.62).** A dissolve from the studio rig to the dark garage car. The explainer panel fades in afterwards. Watermark steady (H/z/tr_laser_garage.jpg).
- **SEPARATION to Chapter Two (f6682-6701, 04:38.42-04:39.21).** Smooth (H/z/tr_sep_ch2.jpg).
- **All other boundaries** are frame-identical to the previous cut, which passed.

## 4. Camera moves: PASS
- The garage move-in (f0-376) is identical to the previous cut: no stutter or warping, and global diff is smooth at 0.2-0.6/frame.
- The push-ins and slow-motion clips are unchanged.
- The only new slow-motion section is the flames clip (0.336x, blend). Its motion is even (global diff 0.8-1.4 every frame), with the accepted blend softness.

## 5. Captions and explainer cards: PASS
- **Spelling and grammar** are correct on all cards checked (H/z/explainers_a.jpg).
- **The maths is correct:**
  - 3,500/12 = 292 cc;
  - 86 x 50.2 mm = 291.6 cc;
  - 720/12 = 60 deg;
  - 13,000 rpm = 1,300 power strokes/s (650 per bank);
  - 820 hp = 611 kW;
  - 611 kW / 1,361 rad/s = 449 N m;
  - 234 hp/L;
  - 68 hp per cylinder;
  - 4.6 ms per revolution;
  - 0.35 g of air per cylinder per cycle;
  - 1,300 injections/s x 35 mg = 45 g/s, which is about 2 MW of fuel energy;
  - 45 deg = 0.58 ms;
  - 90 bar on an 86 mm piston = 52 kN;
  - mean piston speed 21.8 m/s;
  - peak acceleration about 5,900 g;
  - 1,300 Hz excitation;
  - 2,650 rpm at 330 km/h, and 4.9:1.
- **Reading time:**
  - Explainers hold 28 s for about 20-30 words.
  - The shortest lower-third is THE ENGINE COVER: about 3.5 s of full alpha for 8 words, which is 2.3 words/s.
  - All captions are within 3 words/s.
- **Fades:** captions fade over at least 0.8 s of source time (≥2.4 s on screen). Explainer panels fade over 0.9-1.0 s. There are no pop-ins.
- **Layout:** no overlap with the watermark and nothing is cut off. Highlights match the text: trumpets for "Twelve cylinders", bodywork for "Carbon skin", the BYTEFLARE sidepod for "BYTEFLARE RACING 01".
- **Nits (LOW, optional):**
  - "450 N m": "N·m" is the usual form.
  - The "Engine as the chassis" inset frames the gearbox rather than the engine. The text does mention the gearbox.

## 6. Branding: PASS
- **Watermark:** red BYTEFLARE, top right, present on every 0.5 s sample except:
  - 00:00-00:00.5 (black);
  - 00:09.0-00:15.0 (hidden under the title card by design, then back with the V2 shot);
  - 12:46-12:52 (end card, by design).
- **Watermark position and colour:** box about x 1616-1861, y 56-80 at every sample. Median pixel colour is about (186,26,42), which is 227,23,44 at about 88% over dark. Unchanged from v4g.
- **Livery during the split:** the BYTEFLARE decal is whole on the lifting bodywork in the laser block and the flames clip. The garage split (item 15) is identical to the previous cut, which passed.
- **Real team or brand logos:** none. The tyre lettering is below.

## 7. Sound: PASS
| | Integrated | True peak | LRA |
|---|---|---|---|
| Master | **-15.1 LUFS** | **-2.3 dBTP** | 10.4 LU |
| Phone | **-15.8 LUFS** | **-2.7 dBTP** | 10.4 LU |

- **Peaks and loudest moments:**
  - Sample peak is -2.44 dBFS; no samples reach full scale.
  - Short-term maximum is -8.5 LUFS at 12:42 (the finale burnout, intended).
  - Momentary maximum is -7.6 LUFS at 10:54 (the SOUND section).
  - There are no harsh spikes elsewhere.
- **Ducking:** explainers average -20.4 LUFS short-term against -14.0 for clips, so the music sits about 6 LU lower under every explainer (all 15 measured).
- **Edit points:**
  - The click detector found no clicks or pops.
  - No 100 ms window falls below -50 dBFS except the first and last 0.1 s.
  - At the new boundaries the level changes by at most 3.8 LU per 0.3 s, which is a smooth ramp: 00:14.88, 01:21.12, 01:24.92, 02:16.83, 04:38.42.

## 8. Phone version: PASS
- 18,534 frames.
- **Content matches the master** frame for frame: 32x18 thumbnail diff averages 0.43 (max 1.78).
- Decodes with no errors.
- 97.2 MB.
- -15.8 LUFS, -2.7 dBTP.
- The chassis fix is present.

## Re-checked earlier items
| Item | Frames (new) | Status |
|---|---|---|
| Chassis lettering flash (old f2010-2018) | f4937-4945, 03:25.71-03:26.04 | **FIXED**. Steady plate on every frame, including f4940 and f4944 (old f2013, f2017) |
| Pale knob in the lower left, x 40-100, y 555-600 | f5171-5337, 03:35.46-03:42.38 | **LOW, unchanged.** It still toggles (absent on f5176 and f5178, present on f5177 with a yellow-orange tint, f5179-5187 intermittent). Dark and out of focus, barely visible at 1x. H/z/knob.jpg (left new, right old) |
| Roundel notch, right roundel left edge | f5220-5225, 03:37.50-03:37.71 | **LOW, unchanged.** A small straight notch on 4-6 frames. H/z/roundel_r.jpg |
| Tyre and rim lettering in the walk-around | about 02:53-03:01.4 (f4150-4354); small and dim in the garage explainer 02:17-02:44 | **MED, unchanged.** Mirrored "P..ERO"-style sidewall glyphs and rim text are readable at 1x on the front tyre around 03:00 (f4320). This is AI pseudo-lettering, but it is styled like a tyre maker's mark. H/z/tyre_1x_f4320.jpg, H/z/tyre_text.jpg, H/z/tyres_open.jpg. The opening (00:10-00:14, f240-330) shows only faint rim marks |

## Accepted source limits (noted, not failed)
- Garbled "BYTI-LARE" wing lettering, "BYTE ENGIBA", and the nose swoosh.
- Slow explainer backgrounds, with up to 1 s of repeated frames at 09:20.9.
- The garage car and the studio car are different models. This is most obvious at the 00:15 and 02:17 dissolves.
- The cockpit rim roundels left steady as a design element.
- The blend-interpolation double image in the slow-motion clips, including the new flames clip.

## VERDICT: PASS
- The must-fix from v4g (the chassis lettering strobe) is fixed on every frame in the master and the phone version.
- The new structure is correct: no repeats, no missing footage, and every transition dissolves smoothly.
- Loudness is within spec on both files.

**Must-fix:** none.

**Recommended (optional, ranked):**
1. MED: tyre sidewall and rim lettering at about 02:53-03:01.4 (clearest at f4320, 03:00.00). It is legible at 1x and looks like a tyre-brand mark.
2. LOW: the toggling knob at f5171-5337, x 40-100, y 555-600 (orange tint on f5177).
3. LOW: the roundel notch at f5220-5225.
4. LOW nits: "N m" should be "N·m"; the "Engine as the chassis" inset shows the gearbox.
