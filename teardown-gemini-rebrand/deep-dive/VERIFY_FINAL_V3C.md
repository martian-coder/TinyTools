# VERIFY_FINAL_V3C: finished render `deep/v3/deep-v3c.mp4`

Verified 2026-12-20 on the finished file (1920x1080, 24 fps, 142.08 s, H.264 + AAC).
Method: frames every 0.5 s (contact sheets), 1:1 crops at every previously flagged spot, 8 fps tiles around cuts, automated watermark pixel scan (every 0.5 s), YDIF flicker/freeze scan (every frame), blackdetect, silencedetect, ebur128 (peak=true), sample-difference click scan.
Working files: `/tmp/claude-0/s/199483887476/scratchpad/verify_final/` (`sheet_NN.jpg`, `full/*.jpg`, `wm.txt`, `ydif.txt`).

## HIGH fixes from VERIFY_V3C: status in the render

| Previous HIGH | Status | Evidence |
|---|---|---|
| N03 tyre "P ZERO"-style sidewall lettering (opening + 3 s hold) | **FIXED** | Opening ends at source 2.75. The hold at 6.9-9.9 s shows a clean front tyre at 1:1 (`full/c_tyre_hold.jpg`). |
| V2 yellow nose shield (chassis + reassembly) | **FIXED** | No yellow at 16.5-18.0 s or 122.5-127.5 s (`full/nose_a.jpg`, `nose_b.jpg`). A soft grey blur from the master is still visible on the nose tip (LOW). |
| A intake shot with 10 trumpets | **FIXED** (dropped) | Not in the render. |
| A transverse camshaft shot | **FIXED** (dropped) | Not in the render. |
| C crankshaft shot (inline look, low headers) | **FIXED** (dropped) | Not in the render. |
| N14 cursor on the big end | **FIXED** | The last frames before the 92.6 s fade are clean (`full/ex.jpg`). |
| C rotate gizmo on the floor | **FIXED** | FIRING ends at 90.3 s. No ellipse or handle seen. |
| C ghost radiators at the end of DRIVESHAFTS | **FIXED** | 110.8-111.5 s are clean. |
| J floating flap | **FIXED (mostly)** | Only a faint, translucent pale sheet above the sound rings in the last ~0.3 s (120.7-121.1 s). LOW. |
| N13 garage-to-track morph | **FIXED** | The ending starts already on track (129.3 s). No morph seen. |

No Gemini sparkle appears anywhere (bottom right checked on every sampled frame).

## Per-scene table

| Output time | Content | Verdict | Issues | Sev |
|---|---|---|---|---|
| 0.0-6.9 | N03 garage reveal + "INSIDE THE V12" title | OK | No watermark until 6.9 s by design (`wm="late"`; an "ENGINEERING SPECIAL" tag sits top right). Garbled micro-text on the car ("BYTI-FLARE" rear wing, odd glyphs by the cockpit) only at thumbnail size. | LOW |
| 6.9-9.9 | Hold, caption "BYTEFLARE RACING 01" | OK | Tyre clean. The front-wing "BYTEFLAR" runs off the edge of the wing and the rear-wing E is malformed. Caption and watermark are clear of the car. | LOW |
| 9.9-12.3 | N13 rear 3/4 start-up flame, telemetry | OK w/ notes | Garbled **"04"** next to "01" on the engine-cover fin (`full/n13a.jpg`). The flame comes from an off-centre pipe toward the left tyre. The telemetry frame's corner bracket sits right next to the watermark (no overlap). | MED |
| 12.3-16.0 | Card 01 THE TEARDOWN | OK | none | - |
| 16.0-29.0 | V2 THE CHASSIS / BODYWORK | OK w/ notes | Badge fixed. A soft blur patch is still visible on the nose tip. **The V2 livery (red over matte black, no "01", small lettering) differs from the N03/N13 car.** Rear wheels have no tyres early on. | MED (livery) / LOW (blur) |
| 29.0-41.0 | Labelled hold: TWELVE INTAKE TRUMPETS, EXHAUST HEADERS, GEARBOX, CARBON MONOCOQUE | PASS | **12 trumpets (6+6) correct.** About 5 primaries visible on the near bank. Labels are readable and don't overlap each other or the watermark. | LOW |
| 41.0-45.46 | V2 orbit, exhaust glows | **Issue** | **Flames rise out of the trumpets / vee from 44.95 s to the cut at 45.46 s** (`full/gf.jpg`). The trim to source 8.80 is not short enough; it needs about 8.55. The near bank shows 4 primaries into one collector (4-into-1 look). | MED |
| 45.46-66.9 | V2 ENGINE + GEARBOX lift-out, bolts flying | OK w/ notes | One row of 6 trumpets is visible (OK). **The exhaust looks like 4 primaries into one collector** (V8 look). Faint translucent flame/haze above the trumpets at 62.5-65.5 s. Caption matches. | MED (4-into-1) / LOW (haze) |
| 66.9-70.4 | Card 02 HOW IT BREATHES | OK | none | - |
| 70.4-78.2 | N05 INTAKE TRUMPET cutaway | PASS | Matches the caption. No artefacts. | - |
| 78.2-81.5 | Card 03 THE FIRE | OK | none | - |
| 81.5-85.5 | N14 COMBUSTION | OK w/ notes | The last ~0.5 s (85.0 s) turns into a loose campfire-like plume, still under the caption "the flame front drives the piston down". | LOW |
| 85.5-90.3 | C FIRING, telemetry | OK w/ notes | **One row of 7 trumpets** in a single line, the exhaust leaves at block level, and the bank reads inline-ish. That contradicts the V12 (6 per bank). No gizmo. Caption, dial and water/oil readouts don't overlap. | MED |
| 90.3-92.6 | N14 CONNECTING ROD | PASS | Cursor gone. The caption is short (about 2 s) but readable. | LOW |
| 92.6-95.8 | Card 04 THE DRIVE | OK | none | - |
| 95.8-104.0 | C CLUTCH AND GEARBOX | OK w/ notes | Small blue glint at about 98.6 s. "Seven forward gears" can't be checked on screen. Sharp transient in the audio at 101.73 s (looks like a gear-clunk effect; check by ear). | LOW |
| 104.0-111.8 | C DRIVESHAFTS | OK w/ notes | The vee reads as about 90 deg, not 60/65. Red bodywork at the top edge near the watermark, but the watermark stays legible. | LOW |
| 111.8-115.3 | Card 05 THE HEAT | OK | none | - |
| 115.3-119.9 | E RADIATORS, telemetry | OK w/ notes | Radiators and coolant glow match the caption. End-on view shows about 4 pistons side by side across the width (impossible for a vee). | MED |
| 119.9-121.1 | J EXHAUST, telemetry | **Issue** | **The shot is only ~1.2 s on screen and the caption ~1.0 s, too short to read** "pipe lengths tuned to the pressure waves". Sound rings come mostly from the intake trumpets, not the pipes. Faint flap remnant at the top in the last frames. | MED |
| 121.3-129.1 | V2 reassembly | OK w/ notes | Badge fixed (no yellow). Faint blur on the nose tip. The livery mismatch with the next shot is still there. Front wheel without a tyre early on. | MED (livery, same as above) |
| 129.3-136.0 | N13 car on the wet track, telemetry gear 6 | OK | No morph, no tyre lettering readable, no readable gantry banners. Small garbled cockpit text. | LOW |
| 136.0-142.1 | End card hold, BYTEFLARE | OK w/ notes | **The engine cover shows a garbled "D1"/"Dł" number**, "RACING" under BYTEFLARE is mushy, and the rear-wing BYTEFLARE is malformed, all under the end card for 6 s (`full/fe.jpg`). Telemetry correctly off. | MED |

## Branding
- Watermark: present on every non-card shot from 6.9 s to 136.0 s, in the same position, one instance (red-pixel count steady at about 1,410-1,440 per frame, so never doubled or smeared). It is absent only on the title sequence (0-6.9, by design), the five chapter cards, the black dips and the end card. Colour measures R about 202-216 on a near-black background, which matches 227,23,44 at about 88%. Heavy bold geometric sans, consistent with Inter ExtraBold.
- No real team, sponsor, tyre-maker or car-maker logos or lookalikes found. The only remaining brand-adjacent issues are garbled AI numbers and text ("04", "D1", "11ACING"-type micro-text), which are not real marks.
- Livery: N03/N13 (gloss red, big white BYTEFLARE, "01") versus V2 (red over matte black, small lettering, no number) is still two different-looking cars. MED, and only a regeneration or a repaint fixes it.

## V12 correctness (where readable)
- Correct: 29-41 s hold (12 trumpets, 6+6). 41-45 s and 45-67 s show 6 trumpets per visible row.
- Contradicting a V12: 41-67 s, near-bank exhaust reads as 4 primaries into one collector. 85.5-90.3 s FIRING, one row of 7 trumpets with an inline look and block-level exhaust. 104-111.8 s, vee at about 90 deg. 115.3-119.9 s, about 4 pistons side by side end-on.
- No shot shows 6 clear primaries per side.

## Captions, cards and telemetry
- All captions are readable, sit bottom left, and never overlap the dial, the readouts or the labels. Chapter cards are clean.
- Telemetry appears only while the engine runs (start-up, FIRING, RADIATORS, EXHAUST, track) and is off on cutaways, cards and the end card.
- Too short: the EXHAUST caption (about 1 s). CONNECTING ROD (about 2 s) is borderline.

## Technical
- Loudness: **-15.0 LUFS integrated, true peak -2.5 dBTP**, LRA 6.3 LU. PASS.
- Black: only the intended dips at chapter transitions (0.21-0.375 s each at 0, 12.3, 66.9, 78.2, 92.6, 111.8, 121.1, 129.1 s). No unintended black.
- Freeze: no static runs of 6 frames or more (holds use push-ins).
- Flicker: no isolated single-frame spikes apart from the intended hard cuts at 9.88, 45.46 and 136.08 s.
- Audio: no silence gaps. One sharp transient at 101.73 s (ringing burst, not a DC step, so most likely a designed gear-shift hit). LOW, check by ear.
- Interpolation: no visible ghosting in the slow-motion sections sampled (bolts flying 50-60 s, orbit 41-45 s).

## Overall: **PASS WITH NOTES**
All seven previous HIGH issues hold in the render. No new HIGH found.

### MED (recommended before upload)
1. 44.95-45.46 s: intake flames over the trumpets. Trim the V2 6.50-8.80 clip to about 8.55.
2. 119.9-121.1 s: EXHAUST shot and caption too short to read. Lengthen (for example J 35.0-36.2 at speed 0.5) or drop the caption.
3. 9.9-12.3 s "04" and 136-142 s "D1" garbled engine-cover numbers. Paint them into "01" or blank them.
4. V2 vs N03/N13 livery mismatch (16-66 s, 121-129 s).
5. V12 anatomy contradictions: 4-into-1 headers (41-67 s), 7-trumpet inline row (85.5-90.3 s), about 4 pistons end-on (115-120 s). These need regeneration. Accept knowingly otherwise.

## v3d delta check (deliver-v3d.mp4, 1920x1080 24 fps, 140.33 s)
Checked against the EDL `deep-v3d.mp4.edl.json`: V2 clip 6.50-8.55 (40.88-44.96 s), EXHAUST (J) removed, everything after it shifted -1.75 s at the cut (radiators 114.5-119.4, black dip, reassembly 119.5). Frames at 4 fps for 38-50 s and 108-125 s, frame-by-frame across the join, plus a 3 s contact sheet. Working files: `/tmp/claude-0/s/199483887476/scratchpad/verify_v3d/`.

| Check | Result |
|---|---|
| Intake flames (old MED 1) | **Fixed.** At 44.9 s the trumpets are clean. Only the intended header glow remains. Hard cut to the slow-mo at 44.96 s. |
| Radiators -> black -> reassembly (old MED 2) | **Clean.** Luma falls smoothly over about 0.5 s (66 -> 16), black 119.42-119.75 s, then rises smoothly. No flash frame or smear. The RADIATORS caption and the telemetry (dial, temps) fade out with the picture, with no mid-word cut. Telemetry correctly absent on the reassembly. The watermark fades with the dip and returns on the reassembly. |
| Watermark | Present top right on every non-card shot on the contact sheet. Absent only on the title, cards, dips and end card, as before. |
| Continuity | blackdetect: only the intended dips (0, 12.29, 66.42, 77.71, 92.13, 111.33, 119.42, 127.38 s; 0.21-0.33 s each). freezedetect (0.3 s): none. A black tile at "2:06" on the 1/3 fps sheet is a sampling artefact: 124-127 s measures luma about 42 and frames show the reassembled car. |
| Loudness | **-15.0 LUFS integrated, true peak -2.4 dBTP**, LRA 6.4 LU. PASS. |

**v3d: PASS WITH NOTES.** Both targeted MED items are resolved with no regressions. The other notes (garbled "04"/"D1" numbers, V2 vs N03/N13 livery, V12 anatomy) are unchanged from v3c, now at about -0.5 s (after 44.96) or -2.25 s (after 119.4) relative to the v3c timestamps.
