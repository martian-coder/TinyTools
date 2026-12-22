# QC REPORT, round 9: byteflare-v12-deep-dive-v4c-phone.mp4 (teaser + film)

Timecodes are mm:ss.hh at 24 fps. `f` = 0-based file frame. **File TC** counts from the start of the file. **Film TC** = file TC − 34.00 s (the teaser is f0–f815). `S/` = /tmp/claude-0/s/199483887476/scratchpad/verify-v4c/

## VERDICT: FAIL

The teaser, the transitions, the sound, the watermark and the technical spec are all clean. Engine accuracy still fails, though:
- The garage V8 is still on screen for about 6 s at the end of the sidepod shot and through the engine-cover lift.
- Several V2-master shots in Chapter Two are not 6+6: VALVETRAIN and OIL CIRCUIT show 4+4 with a 4-piston cutaway, and Chapter Two opening, EXHAUST HEADERS, THE VEE and CAM COVERS show 5+5.
- Two teaser shots reuse that 5+5 and 4+4 footage.

These shots sit under captions that say "V12", and right next to the new "twelve trumpets in two rows of six" material.

## Defect list

| # | Sev | File TC (frames) | Film TC | Defect | Suggested fix |
|---|---|---|---|---|---|
| E1 | **HIGH** | 03:56.50–04:02.75 (f5676–f5826) | 03:22.50–03:28.75 | **The garage V8 is still visible.** The end of item 14 (THE SIDEPOD, K ≈ 20.5–21.3 s) shows the trumpets through the gap under the lifting cover, with 4 per row clearly at f5736. Item 15 (THE ENGINE COVER, K 21.3–22.9) shows the V8 block and the 4-into-1 headers of one bank (f5772–f5808). The second half of its 24-frame dissolve into V06 carries those headers too. The EDL comment "ends before the engine shows" is wrong. Evidence: S/z/engine_cover.jpg, S/z/garage_engine_zoom.jpg, S/z/engine_onset.jpg | End item 14 at K ≈ 20.4 and drop item 15. V06_lift already shows the cover coming off, over the V12. Dissolve 14 → 16. If the cover beat must stay, darken or paint the gap and the lower engine bay for f5676–f5826. |
| E2 | **HIGH** | 06:53.00–07:31.04 (f9912–f10825) | 06:19.00–06:57.04 | **V2 master shows 4+4.** VALVETRAIN (item 29, V2 42.2–49.6) and OIL CIRCUIT (item 30, V2 49.6–56.9): the cutaway bank has **4 pistons**, with 4 trumpets in each row (f10053, f10501). Evidence: S/z/v2_count3.jpg | Replace these with V12 footage: a new cutaway generated from the owner's V12 stills, or moves over V01_explode / L1_sump (block with 6 bores per bank). Keep the captions. |
| E3 | **HIGH** | 00:14.67–00:16.63 (f352–f399), teaser | – | Teaser shot 8 (V2 43.0–44.4, VALVETRAIN) shows the same **4-piston cutaway**. | Swap in a 6+6 source, e.g. V2 10.0–11.6 or V02_top. |
| E4 | MED | 05:11.54–05:45.04 (f7477–f8281) | 04:37.54–05:11.04 | **V2 master shows 5+5.** Items 22–24: the Chapter Two card shot, EXHAUST HEADERS and THE VEE. Two rows of 5 trumpets, and 5 coil packs per cam cover (f7589, f7906, f8100, f8126, f8208). This comes straight after the new "TWELVE TRUMPETS" / "ENGINE AND GEARBOX" 6+6 shots, so the change in engine is easy to see. Evidence: S/z/v2_count.jpg, S/z/v2_count3.jpg, S/z/v2_survey_1.jpg | Replace with 6+6 footage, or regenerate the Chapter Two V2 range from the V12 stills. As a minimum, crop tighter so that a full row is never countable. |
| E5 | MED | 06:41.12–06:53.83 (f9627–f9932) | 06:07.12–06:19.83 | **V2 master shows 5+5.** CAM COVERS (item 28, V2 35.7–40.5): 5 trumpets per row (f9718, f9744, f9855). | As E4. |
| E6 | MED | 00:12.83–00:14.79 (f308–f355), teaser | – | Teaser shot 7 (V2 28.0–29.4, EXHAUST HEADERS) shows **5+5**. | Swap in V2 8.0–9.5 (flames, 6+6) or a V12-still move. |
| B1 | MED | 03:28.0–03:34.0 (f4992–f5136), and 03:41.7–03:53.3 (f5300–f5600) | 02:54.0–03:00.0, and 03:07.7–03:19.3 | **Some front-tyre sidewall lettering is left.** Most of it is gone (a big improvement on v4h), but faint "P…ERO"-shaped glyphs remain on the lower sidewall in the walk-around (f4992–f5136). In the sidepod shot they sit at the 11–1 o'clock arc above the rim (f5300, f5424, f5600). They are also faint in the item 11 explainer (f4400, f4700). Dark grey on black: barely visible at 1x, but readable with gain or on an HDR or large screen. There is also a small white rim label at 6 o'clock. Evidence: S/z/tyres_zoom.jpg, S/z/tyres_more.jpg | Run another `kill_tyre_text` pass with a lower top-hat threshold (dk) on the lower and upper sidewall arcs for items 11–14, and extend the box to the 11–1 o'clock arc in item 14. |
| L1 | LOW | 00:29.21–00:34.00 (f701–f815) | teaser title | No watermark on the teaser's closing title card. CLAUDE.md asks for the watermark throughout, except under the end card. | Call `put_wm` on the title frames (it sits clear of the centred title). |
| L2 | LOW | 00:29.5–00:34.0 | teaser title | The second title line "ONE MACHINE." is BYTEFLARE red. BRAND.md says a white line, then a gold line. | Recolour it gold (#D9A441), or record red as an approved variant in BRAND.md. |
| L3 | LOW | 08:30–09:11 (items 34–37) | 07:56–08:37 | FIRING ORDER / CRANKSHAFT / TORSIONAL WAVE (V2): the trumpet row reads as about 6–7 and the cutaway as 5–6 pistons. This is AI drift, not 4+4 or 5+5, and is hard to count because of the motion blur. | Accept, or replace along with E4. |
| L4 | LOW | 02:14–02:41, 09:44–10:11 | 01:40–02:07, 09:10–09:37 | Carry-over: "450 N m" should be "450 N·m" ("Engine as the chassis", "The carbon clutch"). | Text fix. |
| L5 | LOW | 03:56–04:02 | 03:22–03:28 | The watermark sits over the car's "01" / "BY…" rear-wing lettering. It is still legible. This goes away with E1. | – |
| N1 | info | 00:33.38–00:34.54 (f801–f829) | join | The teaser-to-film join has 1.2 s of black and 0.7 s below −40 dBFS (no gap reaches 1 s or falls below −50 dBFS). It reads as a deliberate breath. | Optional: trim 6–8 frames. |

The v4h LOW items are unchanged: the pale knob toggle and the roundel notch, now about film 03:05–03:09. The accepted source limits also stand: garbled "BYTI-LARE" and "BYTE ENGIBA" text, the nose swoosh/chevron, and the slow explainer backgrounds.

## 1. Technical: PASS
- **Video:** H.264 High, 1280x720, yuv420p, 24 fps, **19,329 frames, 805.375 s**.
- **Audio:** AAC LC, 48 kHz stereo, 805.397 s. A/V differ by 22 ms.
- **Frame count:** 816 teaser frames + 18,513 film frames (EDL sum) = 19,329, which matches.
- **Size:** **95.2 MB (95,205,737 B)**, under 100 MB.
- **Decode:** a full decode with `ffmpeg -f null` reports no errors.

## 2. Scenes: PASS (apart from the engine shots, see 4)
**Method:**
- Decoded every frame to 320x180 grey (S/g.npy). For each frame: mean, global diff, 16x9 tile-diff max, and a block toggle score (S/tools/frames.py).
- Sampled at 0.5 s in the teaser and 2 s in the film (386 film samples), in contact sheets S/sheets/teaser.jpg and film00–10.jpg.

**Findings:**
- **Black frames:**
  - f0–6 (teaser fade-in);
  - f705–720 (teaser falls to black before the title);
  - f801–829 (title fade-out, then the film's own 30-frame fade from black);
  - f19325–19328 (end).
  - All are intended.
- **No flash frames.** No frame is 12 or more grey levels off both its neighbours.
- **Global diff:** the film maximum is 5.6 (the N13 burnout, real motion). The teaser maximum is 14.6, on the designed beat cuts that carry an exposure lift.
- **Repeated frames:**
  - Only inside the explainers, which play at 0.036–0.071x: items 9, 11 and 40 (up to 7 frames, accepted before), and new items 50 and 52 (up to 7 and 10 frames). Measured motion in 50 and 52 is about 0.05 px/frame at 1280 width, so the holds cannot be seen.
  - Static teaser title card.
  - The end card's 4-frame steps (zoom 0.02 over 7 s).
  - No freeze inside a clip.
- **Toggle scan:**
  - The top hits are teaser beat cuts, HUD digits (08:40), and the garage walk-around knob (03:39–03:43, the known LOW).
  - No new morph glitch.
- **No bad crops.** The letterbox is a constant 92 px top and bottom across the teaser shots.

## 3. Transitions: PASS
- **Film boundaries (all 59 checked):** diff and tile-diff were measured across each boundary. Frames before, at the middle of, and after every dissolve are in S/sheets/trans0–2.jpg.
- **Dissolves:** all smooth, with a maximum diff of 5.6, inside moving shots.
- **Item 18 hard cut** (V03 4.90, the same source, continuous): diff 2.69 against a 2.58 baseline, so the cut cannot be seen.
- **Joins into and out of the new V12 moves** (15→16, 21→22, 49→50, 50→51, 51→52, 52→53, 53→54): clean dissolves with no size snap.
- **Teaser:** 15 four-frame dissolves on the bar line (every 44 frames), each with a planned exposure lift of 1.18x for 3 frames. The fall to black at f694–707 and the title fade are smooth.

## 4. Engine accuracy: FAIL
Counts were made from native-resolution crops (S/z/engines_0–2.jpg, v2_count*.jpg, v2_survey_0–4.jpg).

| Section | Source | Count | Result |
|---|---|---|---|
| Teaser shots 4, 5, 6, 13; film items 16–21 and 50–53 | owner's V12 stills | **6+6**, one bank of 6 bores (V01, L1) | PASS |
| Ch.1 laser block, items 3–10 (00:15–02:17 film) | V2 | 6+6 (f2846, f2880; inset in "Twelve cylinders, 2 × 6") | PASS |
| Teaser shots 2, 3 | V2 8–11.6 | 6+6 | PASS |
| **Garage walk-around tail + engine cover**, items 14 and 15 | N03 (garage) | **4+4 V8** | **FAIL, E1** |
| **Ch.2 card, EXHAUST HEADERS, THE VEE**, items 22–24 | V2 20.5–34.9 | **5+5** | **FAIL, E4** |
| **CAM COVERS**, item 28 | V2 35.7–40.5 | **5+5** | **FAIL, E5** |
| **VALVETRAIN, OIL CIRCUIT**, items 29–30 | V2 42.2–56.9 | **4+4, 4-piston cutaway** | **FAIL, E2** |
| FIRING ORDER to TORSIONAL WAVE, items 34–37 | V2 57.5–74.8 | about 6–7 per row (blurred) | LOW, L3 |
| Drive / Heat / Sound, items 39–49; BACK TOGETHER, item 54 | V2 | front views, about 6 per bank, cannot be counted exactly | pass |
| Teaser shot 7 / shot 8 | V2 28.0 / 43.0 | 5+5 / 4+4 | **FAIL, E6 / E3** |

## 5. Camera moves (new V12 shots): PASS
- **Method:** ECC affine motion between frames (on 320x180) for items 16–21, 51 and 53. Jitter is the deviation from the 9-frame smoothed path.
- **Jitter:** p95 ≤ 0.025 px and maximum 0.044 px at 320 width (≤ 0.18 px at 1280). That is perfectly smooth, with no stepping.
- **Speed:** zoom is about 0.1% per frame and translation 0.13–0.40 px per frame (at 320). Item 53, the fastest, still has a jitter p95 of 0.008.
- **Joins in and out:** see 3.

## 6. Branding
**Watermark: PASS**
- Present on every frame except:
  - f0–6;
  - the teaser title card f701–815 (L1);
  - the film title card at film 00:09.1–00:15.0 (as designed, unchanged);
  - the end card from 12:44.8 film.
- **Position:** constant at x 1078–1241, y 38–53 in the teaser (above the letterbox) and the film.
- **Colour:** median RGB (187, 22, 39), which is 227,23,44 at about 88% over dark.
- **Over red bodywork:** still legible (S/z/wm_red_on_red.jpg).

**Gemini sparkle: PASS**
- Bottom-right top-hat scan on every frame. Every cluster was inspected (S/z/br_sparkle.jpg): carbon weave, fasteners, metal highlights, the floor and the HUD readout.
- The white object at f6760–6840 is a floor fastener in the V01 still. The source stills' corners are clean (S/z/stills_br.jpg).

**Real or pseudo marks: MED, B1**
- Tyre lettering: see B1.
- No yellow badges. A saturated-yellow scan of items 14–15 found 0 px.
- The chassis plate (old v4h fix region, now f5740–5780) is clean (S/z/chassis_item15.jpg).
- No stickers beyond the accepted pseudo-text.

**Livery: PASS**
- The V06 cover reads **BYTEFLARE / BYTEFLARE RACING / 01**, and 01 is on the nose.
- The garage car has 01 on the nose and BYTEFLARE on the sidepod and wings.
- The end card wordmark and slash are correct.

## 7. Captions and explainers: PASS (nits L2, L4)
- **Spelling:** correct on all 20 captions, 15 explainers, 5 chapter cards, the title card and the teaser text ("EVERY BOLT." / "EVERY PISTON." / "EVERY SECRET.", "TWELVE CYLINDERS." / "ONE MACHINE.").
- **Facts agree everywhere:**
  - 3.5L V12 · 13,000 RPM · 820 HP appears identically on the teaser spec line, the title card and "BYTEFLARE RACING 01" (820 hp = 611 kW at 13,000 rpm).
  - New maths: each bank fires 6 times per 2 revs, so 13,000 / 60 × 3 = **650/s per bank**.
- **Timing:**
  - Shortest caption: THE ENGINE COVER, 3.9 s for 9 words (2.3 words/s). Every other caption is 5.7–17 s at ≤ 1.7 words/s.
  - Explainers hold for 28 s.
  - Teaser text beats: about 1.3 s at full opacity for 2 words.
- **Box placement on the new shots:**
  - **"Two banks of six"** frames exactly the 2 × 6 trumpets (S/z/explainers_v12.jpg).
  - **"Dry-sump oil system"** frames the crankcase and crank, the bottom end the text talks about, on a block with 6 bores per bank.
  - Both boxes track their shots, and the panels sit clear of the watermark.
- **Conflict:** the captions "THE ENGINE COVER", "EXHAUST HEADERS", "THE VEE", "CAM COVERS", "VALVETRAIN" and "OIL CIRCUIT" sit over the non-V12 engines in E1, E2, E4 and E5.

## 8. Sound: PASS
| | Integrated | True peak | LRA |
|---|---|---|---|
| Whole file | **−15.9 LUFS** | **−2.1 dBTP** | 10.7 LU |
| Teaser 0–34 s | −15.7 LUFS | −2.1 dBTP | 1.7 LU |
| Film 34 s to end | −15.9 LUFS | −2.8 dBTP | 10.8 LU |

- **Peaks:** sample peak −2.12 dBFS.
- **Short-term maximum:** −9.3 LUFS at 13:14.5 (the finale burnout, intended). Other regions above −11: 07:05, 11:27, 11:35–11:44 and 13:12–13:20, all designed peaks. No harsh spikes.
- **Momentary maximum:** −8.2 LUFS at 11:27 (SOUND).
- **Silence:** no gap over 1 s. The only 100 ms windows below −50 dBFS are 0.3 s at 00:33.8 (the join) and the last 0.1 s.
- **Clicks:**
  - Second-difference detector: no click at any film boundary.
  - The film's candidates (00:36.9–00:46.9, 02:55–03:16, 05:00, 09:39–09:43 …) are transients in the source sound, not at edit points.
  - The teaser's candidates all fall on the 0.25 s beat grid (kicks and ticks).
- **Teaser-to-film join:**
  - The teaser sting decays to −44 LUFS momentary at 33.9 s.
  - The film rises to −16 LUFS momentary by 35.5 s, a clean 1.5 s ramp with no level jump.
  - The film's short-term level settles at −16 within 3 s, matching the teaser's −15.7 integrated.

## CLAUDE.md checklist (items 2, 3, 5)
- **2. Generator watermark: PASS.** No Gemini sparkle on any frame. The bottom-right scan covered every frame, every hit cluster was inspected, and the stills' corners are clean.
- **3. BYTEFLARE branding: FAIL.**
  - Watermark: correct (position, colour, opacity, top right above the letterbox).
  - Livery: correct (BYTEFLARE / BYTEFLARE RACING / 01).
  - No sparkle or yellow badges.
  - But faint tyre-maker-style sidewall lettering remains (B1, MED).
  - The teaser title card has no watermark and uses red instead of gold (L1, L2, LOW).
- **5. Sound level: PASS.** −15.9 LUFS integrated, −2.1 dBTP true peak, no harsh spikes.

## Evidence index
- **Sheets:**
  - S/sheets/teaser.jpg (0.5 s samples);
  - S/sheets/film00–10.jpg (2 s samples);
  - S/sheets/trans0–2.jpg (each boundary: before / middle / after).
- **Engine:**
  - S/z/engine_cover.jpg, garage_engine_zoom.jpg, engine_onset.jpg (E1);
  - S/z/v2_count.jpg, v2_count3.jpg, v2_survey_0–4.jpg, engines_0–2.jpg (E2–E6).
- **Tyres:** S/z/tyres_front.jpg, tyres_zoom.jpg, tyres_more.jpg, tyres_other.jpg.
- **Branding:**
  - S/z/teaser_full.jpg (letterbox, watermark, title);
  - S/z/br_sparkle.jpg, v01_br.jpg, stills_br.jpg (sparkle);
  - S/z/wm_red_on_red.jpg, wm_collision.jpg;
  - S/z/explainers_v12.jpg;
  - S/z/chassis_item15.jpg.
- **Data:**
  - S/edl.txt and S/edl.json (EDL timing);
  - S/frames.txt (black, duplicate and toggle lists);
  - S/eb.txt and S/loud.npz (loudness);
  - S/m.npz (watermark and bottom-right metrics).
