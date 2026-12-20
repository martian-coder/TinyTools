# BYTEFLARE "Inside the V12" — source QC & continuity audit (verify-v3)

Auditor: verify sub-agent. Date: 2026-12-20. Every clip was frame-sampled at 1 fps (contact sheets in `sheets/`), at 4 fps around transitions (`sheets/dense_*.jpg`), and at full resolution with 2–5x crops for logos, text and cylinder counts (`c_*.png`, `g_*.png`, raw frames in `fr/`). Duplicate footage was measured numerically (64x36 frame difference at 4 fps, `tools/dup.py`), and V2 was mapped back to its sources (`tools/v2map.py`). Sharpness (Laplacian variance) and pop/cut spikes are in `qc.txt`.
All paths below are relative to `/tmp/claude-0/s/199483887476/scratchpad/verify-v3/`.

---------------------------------------------------------------------------------------------------
## 0. Headline findings (read these first)

1. **V2's "native" BYTEFLARE label is not native.** In the raw clip N02 the car carries AI pseudo-logos (a gold bar on the nose, a square "K" badge on the chassis side, a swirl mark under the airbox) and no BYTEFLARE text at all. V2 painted those out (soft blur patches are visible on the nose tip and the chassis beside the front tyre) and **pasted a small flat "BYTEFLARE" decal with a red underline** on the sidepod. On the lifted engine cover (V2 ~12–41 s) a second flat decal covers a pseudo-sponsor sticker. Evidence: `c_N02_0_front.png` vs `c_V2_0_front.png`, `c_N02_0_rear.png` vs `c_V2_0_rear.png`, `c_N02_pseudologos.png`, `fr/N04_6.png` vs `fr/V2_16.png`, `c_V2_0_smudges.png`.
   -> The owner likes this look, so it can stay, but the patches are exactly the "patchwork" he objects to when looked at closely. They are small and soft at 1080p viewing size.
2. **The V2 car and the N13 car are different cars.** V2/N02/N04 is a plain red-over-black car with no livery text. N13 and the K chain (N15/N01/N03/N09/N11/N18) carry the owner's chosen livery natively: big white BYTEFLARE on the sidepod and rear wing, "BYTEFLARE RACING", "01". **No clip shows the V2 studio teardown car in the N13 livery.** Making the opening match N13 needs regeneration (prompt in section 5), or the K-chain garage reveal (0–8.4 s) used as the opening.
3. **Real-brand marks:**
   - K chain: a **Ferrari prancing-horse shield** and "…Carre…"-style sponsor text appear on the sidepod/chassis from **~8.5 s** to the end of every K clip (N03, N09, N11, N18). Evidence: `g_shield_onset.png`, `c_N03_12_shield.png`, `c_N18_37_shield.png`.
   - N17 ending: **"PIRELLI" on the tyre sidewalls** (34–40 s). Evidence: `c_N17_38_pirelli.png`. N06's ending car also has yellow-band tyres of the same style.
   - **None of these can be painted out without visible patchwork**: they move, change perspective and sit on curved, lit bodywork. Treat them as DROP.
4. **There is no correct V12 for most of the footage.** Counted conservatively:
   - **N02 3–10 s: two rows of 6 trumpets = 12, V layout. OK.** (`g_chassis_engine.png`)
   - N04 0–10.8 s (engine in the chassis): 6 trumpets visible in the near row, the far row hidden. **Likely OK.**
   - **After the hard cut at N04 10.88 s the engine becomes a V10**: 5+5 trumpets and 5 coil packs per bank (`fr/N04_14.png`, `fr/N04_17.png`, `c_N04_24_V10.png`). It also grows a gearbox at both ends (14–18 s).
   - N04 32–41 s: front cutaway with **4 pistons and 8 trumpets** (`g_N04_ign.png`). WRONG.
   - D 31.5–40 s: **inline-4**, single bank, 4 pistons (`c_D_33_inline4.png`). Very wrong. V2 uses it at 40.5–49.6.
   - N00/N06/N07/N17/N08/N10/N19 chain: one bank of **5 pistons**, 9 trumpets visible (`c_N00_13_pistons.png`), so a V10. The front view (N07 36–39) shows 4 pistons in the middle.
   - K chain and N16: **V8** (4+4 trumpets, 4 coil packs per head, `g_K1.png`, `g_K2.png`, `g_N16.png`).
   - **"Adding extra pistons" by compositing onto moving AI 3D footage is not possible without visible patchwork.** The honest options are: (a) keep only the shots where the count isn't legible and don't linger on the others; (b) regenerate (section 5).
5. **Gemini sparkle** is in every raw N clip and D, bottom right at about x 1135–1185, y 575–625 (1280x720). V2 already has it removed cleanly: sampled at 2.5, 30 and 50 s, no smudge (`c_V2_sparkle_area.png`).
6. **Native resolution is 720p for everything.** V2 is a 1080p upscale of the same 720p frames, with no extra detail. Perceived blur gets worse later in each chain: Laplacian sharpness halves from about 300 to about 100 after ~20 s in N00/N04, and drops to about 35–75 on the reassembled-car endings of N06/N17 (`qc.txt`). Slow motion and zooms above about 1.3x on 720p will look soft. A quality upscaler (Real-ESRGAN/Topaz-class) plus light sharpening is recommended before any slow-mo.
7. **Unique footage is only about 3.8 minutes in total, and only about 2–2.5 minutes is clean** (correct branding and not obviously wrong engine). Reaching 12+ minutes means roughly 3x stretch (slow-mo + held zooms + cards + narration). Section 3 shows how. Regenerating 6–8 new clips would let 12 minutes feel natural rather than padded.

---------------------------------------------------------------------------------------------------
## 1. Duplicate map (never use the same footage twice)

| Family | Clips | Shared portion (identical frames) | Unique tails |
|---|---|---|---|
| G (intro) | N02 | — | N02 0–10 (only source of the reveal + split) |
| A (split chain) | N12 ⊂ N04; D = N04 until 31.5 s | N04 0–31.5 = D 0–31.5; N12 = N04 0–20 | N04 31.5–41 (front ignition cutaway); D 31.5–40 (inline-4 heads-off) |
| C (firing chain) | N08 ⊂ N10 ⊂ N19 ⊂ {N00, N06, N07, N17} | identical 0–31.25 s (N19 to 30 s) | N00 31.25–41 radiators + sound rings + exhaust; N06 31.25–41 car reassembled ALL-BLACK; N07 31–40 radiators cyan/orange; N17 31.25–41 radiators → red/grey car (PIRELLI) |
| K (garage car) | N15 ⊂ N01 ⊂ N03 ⊂ {N09, N11, N18} | identical 0–30/31.25 s (N09 23–31 is the same shot with slight tonal differences) | N09 31–41 scan + exploded engine; N11 31.5–41 trumpet airflow close-up; N18 31.5–40 gearbox separated |
| solo | N13, N05, N14, N16 | — | — |

N00 does not continue from N04's last frame (frame difference 31); it is a separate generation.

**V2 master segment map** (confirmed by frame matching): N02 0–9.6 → N04 0–30.9 → D 30.9–40.0 → N04 33–41 → C (N17/N00) 0–30.9 → N07 30.9–39.95 → N00 32–41 → N02 reversed 4→0 → end-card hold. Hard cuts in V2 at 9.62, 20.5 (internal N04 cut) and 49.62 s.

---------------------------------------------------------------------------------------------------
## 2. Scene-by-scene audit

Legend for engine: **OK** (12 / 2x6 V), **WRONG** (count legibly not 12), **N-L** (not legible). Slow-mo: 0.5x = safe for frame interpolation; 0.75x = careful; 1x = do not slow (flames, smoke, streaks, particles).
Sparkle = Gemini mark present bottom right (all raw clips, removable on dark floor; check frames where it overlaps parts, listed).

### N02 (10.0 s) — studio reveal + bodywork split (the opening; V2 0–9.6)
| Time | Shows | Livery | Engine | Issues | Verdict | Slow |
|---|---|---|---|---|---|---|
| 0.0–2.5 | Red/black car, 3/4 front, slow orbit, dark tiled studio | No wordmark. Pseudo-logos: gold bar on nose tip (box ~215,450–275,490), square "K" badge on chassis side (~620,365–660,405), swirl mark under the airbox (~795,270–825,295), marks on the rear-wing endplate (~1090,250) | — | sparkle; smooth | USE-WITH-FIX: use the V2 version (owner-approved: marks painted out, decal added) or paint out the 3 marks in N02 (static-ish orbit, so a tracked clean plate is feasible; still soft) | 0.5x OK |
| 2.5–5.0 | Bodywork lifts on red laser lines, engine revealed | pseudo-sponsor sticker on the lifted cover (~735,100–815,135 in N04 framing) | 12 trumpets visible from ~4 s | sparkle | USE (V2 version) | 0.5x OK |
| 5.0–9.0 | Cover hovers, engine in chassis glows | same | **OK, 2x6 trumpets** (`g_chassis_engine.png`) | best V12 shot in the whole set | USE + HOLD (zoom on the trumpets) | 0.5x OK |
| 9.0–10.0 | Exhaust flame bursts | — | OK | flames | USE at 1x | 1x |
Duplicates: none (V2 0–9.6 is this clip, upscaled, with paint-outs and decal).

### N04 (41.0 s) / N12 (prefix 0–20) / D (identical 0–31.5)
| Time | Shows | Livery | Engine | Issues | Verdict | Slow |
|---|---|---|---|---|---|---|
| 0–10.8 | Chassis, engine and gearbox separate along laser lines, bolts float, cover hovers top | pseudo-sponsor sticker on the cover (V2 covers it with a flat BYTEFLARE decal) | near row 6 trumpets → likely OK | sparkle on the floor; good sharpness (~240) | USE (V2 version) | 0.5x OK (bolts slow, fine) |
| 10.88 | **hard cut** (internal) | | | | cut point | |
| 10.9–20.5 | Engine + gearbox alone, airflow streaks into the trumpets, camera rises to a top view | — | **WRONG: 5+5 trumpets, 5 coil packs; gearbox casing at BOTH ends** (14–18 s) | geometry error | USE-WITH-CAUTION, 1x, no holds; crop tighter at 14–18 s so the double gearbox and the trumpet count don't read | 0.75x max (streaks) |
| 20.5–25.3 | Orbit to the gearbox rear, V shape | — | WRONG (5+5 legible at 24 s) | — | USE-WITH-CAUTION, keep moving | 0.5x OK |
| 25.3–26.0 | **morph**: gearbox turns translucent and melts away (`dense_N04_23.5.jpg`) | | | morph glitch | DROP these 0.7 s (cut or dissolve over them) | — |
| 26.0–31.5 | Engine without gearbox, cams exposed, light bars | — | WRONG (5 per bank; 4+4 front trumpets at 31) | — | USE-WITH-CAUTION | 0.5x OK |
| 31.5–33.0 | (N04) transition into a front cutaway | | | morph | DROP | |
| 33.0–41.0 | Front cutaway, gold oil lines, 2 cylinders fire with glow | — | **WRONG: 4 pistons + 8 trumpets** (`g_N04_ign.png`) | looks like a 4-cylinder | DROP (owner's exact complaint); at most 2 s at 1x as "combustion" b-roll with a tight crop on one glowing cylinder | 1x |
| D 31.2–32.3 | **morph**: V engine dissolves into an inline block (`dense_D_30.5.jpg`) | | | morph | DROP | |
| D 32.3–40.0 | Inline-4 cutaway: 4 pistons, single bank, cams on top, slow orbit | — | **WRONG (inline-4)** (`c_D_33_inline4.png`) | — | **DROP** (V2 40.5–49.6 must be removed) | — |

### Chain C: N00 / N06 / N07 / N17 (41 s) and N08 (0–10), N10 (0–20), N19 (0–30)
Identical 0–31.25 s in all seven; describe once.
| Time | Shows | Livery | Engine | Issues | Verdict | Slow |
|---|---|---|---|---|---|---|
| 0–10 | Engine "starts": cutaway, cylinders flash, exhaust flames, gold oil lines, holographic rings on the floor | — | N-L/WRONG: 7–8 trumpets in one row, 4–5 firing pistons (`g_D_N00a.png`) | sharpest section (~300–340); flames | USE (the engine-running chapter; add corner telemetry here) | 1x for flames; 0.75x elsewhere |
| 10–13 | Side cutaway, crank turning | — | **WRONG: 5 pistons in a row, 9 trumpets** (`c_N00_13_pistons.png`) | — | USE-WITH-CAUTION; crop to the crank (lower half) or keep short | 0.5x OK |
| 13–20 | Cyan torsional "wave" along the crank, camera pushes to the crank nose | — | WRONG (5 pistons visible) | — | USE (strong explainer shot) with a crop that favours the crank | 0.5x OK |
| 20–24.2 | Clutch/gearbox cutaway, gears visible | — | N-L | **continuity**: the gearbox appears at the same end as the crank pulley seen at 12–19 s | USE | 0.5x OK |
| 24.2–25.8 | **morph**: whole engine turns ghost-translucent while the driveshaft extends (`dense_N00_23.5.jpg`) | | | morph | use only as a dissolve, or DROP | — |
| 25.8–30.4 | Glowing driveshaft / diff, camera low | — | N-L | soft (~110) | USE | 0.5x OK |
| 30.4–31.9 | **morph**: radiators fade in, driveshaft dissolves (`dense_N00_29.5.jpg`) | | | morph | dissolve or DROP | — |
| **N00** 31.9–35 | Front view with radiators; translucent "sound-wave" ghost rings off the trumpets and exhausts, ring on the floor | — | N-L (V visible, ~8 trumpet tops) | rings look like smearing | USE-WITH-CAUTION (max 3 s, 1x) | 1x |
| **N00** 35–41 | Radiators, glowing exhaust, ghost wheels | — | N-L | soft (~100–150) | USE (V2 97–105) | 0.75x |
| **N06** 31.9–35 | Car chassis assembles around the engine, red laser lines | **all-black/grey car, yellow-band tyres** (Pirelli-style) | N-L | identity mismatch | DROP (wrong car) | — |
| **N06** 35–41 | Rear of the reassembled matte-black car | no red, no wordmark | — | very soft (lapvar 34–43) | DROP | — |
| **N07** 31–40 | Front view, radiators fill cyan → orange, 4 pistons glow orange at 39 s, steam wisps | — | WRONG-looking at 36–40 (4 pistons in the middle of the V) | good sharpness (~280–330) | USE 31–36; caution 36–40 (keep wide, no hold) | 0.5x OK |
| **N17** 31.9–34 | Radiators, ghost trumpet rings | — | N-L | rings | USE-WITH-CAUTION 1x | 1x |
| **N17** 34–41 | Red/grey bodywork drops onto the car; finished car rear 3/4 | red/grey split, **no BYTEFLARE; "PIRELLI" on tyres** (`c_N17_38_pirelli.png`) | — | soft; real brand | **DROP** | — |

### K chain: N15 (0–10) ⊂ N01 (0–20) ⊂ N03 (0–30) ⊂ N09 / N11 / N18
| Time | Shows | Livery | Engine | Issues | Verdict | Slow |
|---|---|---|---|---|---|---|
| 0–3 | Dark garage, car fades up, small in frame | matches the owner's reference | — | very dark (lapvar 34–120) | USE as the fade-in | 0.5x OK |
| 3–8.4 | Ceiling lights bang on, car revealed 3/4 front, slow push | **matches the reference**: BYTEFLARE on the sidepod, nose, front-wing endplates, "BYTEFLARE RACING", "01". Rear wing reads **"BYT=FLARE"** (pylon occludes the E, `c_N03_5_rearwing.png`, `c_N03_9_rearwing.png`). Endplate "BYTFLARE". Tyre sidewall shows mirrored "ZERO"-like text (Pirelli P Zero-like, small) | — | sparkle | **USE (best native-livery reveal; no racing)** | 0.5x OK |
| 8.4–13 | Continued push-in | as above + **Ferrari-style shield appears ~8.5–9 s** behind the front tyre (`g_shield_onset.png`) | — | real brand | DROP from 8.5 s | — |
| 13–21 | Close tracking along the sidepod | shield + "BxtonCarre" text (`c_N03_16_shield.png`); "BYTE ENGINA"-style garbled text on the engine cover (`c_N03_16_engcover_text.png`) | — | real brand + garble | DROP | — |
| 21–23 | Bodywork lifts off | shield on the chassis | V8 | — | DROP | — |
| 23–31 | Engine in chassis, close | shield on the chassis at left (24–29 s) | **WRONG: V8, 4+4 trumpets** (`fr/N03_29.5.png`) | real brand | DROP | — |
| N09 30–30.6 | morph (radiator dissolves) | | | morph | — | — |
| N09 31–35 | Engine with cyan scan line | shield top left at 35 s | WRONG V8 | — | DROP | — |
| N09 35.5–41 | Engine on the floor, headers apart, pistons exposed | — | WRONG V8, 3–4 pistons | — | DROP | — |
| N11 31.5–35 | Engine close in the chassis | shield edge possible at the left | WRONG V8 | — | DROP | — |
| N11 35–41 | Trumpet close-up with cyan airflow | — | WRONG: 8 trumpets legible | — | DROP (or 1x tight crop on 2 trumpets as macro b-roll) | 1x |
| N18 31.5–40 | Gearbox and engine pulled apart from the chassis | **large Ferrari shield + "Carre…" on the chassis** (`c_N18_37_shield.png`) | WRONG V8 | real brand | DROP | — |

### N13 (10.0 s) — garage rev, then night track
| Time | Shows | Livery | Issues | Verdict | Slow |
|---|---|---|---|---|---|
| 0–1.2 | Rear 3/4 in the garage, exhaust flame, burnout smoke | **best match to the reference** (rear wing BYTEFLARE, endplate BYTEFLARE 01, RACING) | "01" doubled on the engine-cover fin ("0I 01"); sparkle | USE (closing, or a pre-title tease of the finished car; no racing) | 1x (smoke) |
| 1.2–5.5 | Cut/morph onto a night track, wheelspin over the start line | as above | **gantry pseudo-sponsor banners** ("bindlon", "Rexiant"-style, `c_N13_4_gantry_banners.png`); rain spray; motion blur (lapvar ~100) | RACING — not for the opening; ending only; banners need blurring (small, distant: feasible) | 1x |
| 5.5–7.5 | Side tracking shot, car sliding | clean BYTEFLARE sidepod + RACING | — | USE at the END only | 1x |
| 7.5–10 | Head-on, spray | **nose text garbled** (`c_N13_8.5_nose.png`) | garble | DROP 8–10 | — |

### N05 / N14 / N16 (10 s each) — "teardown lab simulator" (HUD clips)
All three have window chrome, a model tree, graphs, a timeline bar, **garbled AI text everywhere** ("RYTEPLAGE // Y12-S500 SIMULATOR", "TULERRED CAN LOGE"), a **mouse pointer** (N05 ~990,385 at 6–9 s; N16), and the sparkle over the right panel. As delivered: **DROP** (exactly the cluttered telemetry the owner rejected).
Salvage option: a clean 16:9 crop of the central render (x 225–1045, y 100–561 → 1.56x upscale, slightly soft):
| Clip/time | Shows | Engine | Crop clean? | Verdict |
|---|---|---|---|---|
| N05 0–4.5 | Single intake trumpet, cyan airflow, injector spray | single runner, OK | yes | USE-WITH-FIX (crop) as "going inside" macro |
| N05 4.5–5.8 | morph (scene jump, pop spikes in `qc.txt`) | | | DROP |
| N05 5.8–10 | Valve train with callout labels | — | no (labels in the render, pointer) | DROP |
| N14 0–3.5 | Combustion in one cylinder, flame front | single cylinder, OK | yes (`fr/N14_2.png`) | USE-WITH-FIX (crop) |
| N14 3.5–10 | Piston/rod down to the crank, oil film on the journal | OK | mostly (check small labels near the right panel) | USE-WITH-FIX (crop) |
| N16 0–4.5 | Cooling/oil circuits on the engine | **WRONG: V8, 4+4 trumpets** (`g_N16.png`) | yes | crop to the radiator/pump side only, or DROP |
| N16 5–10 | Plain red car, airflow arrows, FEA panel | — | panel overlaps the render | DROP |

---------------------------------------------------------------------------------------------------
## 3. Recommended running order (one car identity per chapter, no repeats)

Base: the V2 studio car for the whole teardown (owner-approved), with the K-chain garage reveal and N13 as bookends because they carry the correct native livery. The set changes from garage to studio; a chapter card motivates the jump ("THE TEARDOWN"). If the owner wants a single car identity start to finish, regenerate (section 5, R1–R2).

Times are output seconds. "Hold" = freeze frame or slowest-section push-in of 1.0→1.2x with labels and narration. Telemetry = small corner HUD (RPM / oil temp / oil pressure / throttle) in BYTEFLARE red/white/cyan, only during running shots.

| # | Chapter | Source & range | Treatment | Out dur | Narration topic |
|---|---|---|---|---|---|
| 1 | Cold open | black + engine sound + title card (BRAND.md layout) | card | 0:12 | "One engine. Twelve cylinders. 13,000 rpm." |
| 2 | The car | K chain N03 0–8.4 (garage lights bang on; clean livery) | 0.5x + 4 s hold on the sidepod BYTEFLARE | 0:21 | BYTEFLARE RACING 01, the car |
| 3 | Pre-title tease | N13 0–1.2 (garage burnout, no track) | 1x, then cut to black | 0:03 | "Before it runs, we take it apart." |
| 4 | Chapter card "THE TEARDOWN" | card | — | 0:06 | |
| 5 | Studio reveal | V2 0–2.6 (=N02 0–2.6, owner-approved patch version) | 0.4x + 5 s hold | 0:12 | the chassis, the monocoque |
| 6 | Bodywork off | V2 2.6–9.0 (=N02) | 0.5x | 0:13 | carbon bodywork, quick-release fasteners |
| 7 | **The V12 reveal** | N02 ~6.0–7.0 frame | hold 15 s, slow push to the trumpets, numbered 1–12 labels on the two banks | 0:15 | **2x6, 60°/65° V, twelve trumpets**: the only shot that legitimately shows 12 |
| 8 | Flame burst | N02 9.0–10.0 | 1x | 0:01 | |
| 9 | Separation | N04 0–10.8 (V2 10–20.5) | 0.5x + 6 s hold on the gearbox interface | 0:28 | engine as a stressed member, bellhousing |
| 10 | Chapter card "BREATHING" | | | 0:06 | |
| 11 | Airflow | N04 10.9–14.0 + 18.5–20.5 (skip the 14–18 top view: double gearbox, 10 trumpets legible) | 0.75x, no holds | 0:07 | ram air, trumpets, variable-length intakes |
| 12 | Inside an intake | N05 0–4.5 crop | 0.5x | 0:09 | air speed, injector timing |
| 13 | Orbit | N04 20.5–25.3 | 0.5x (avoid holding at 24 s) | 0:10 | the V angle, firing order |
| 14 | Cams & heads | N04 26.0–31.5 | 0.5x | 0:11 | DOHC, pneumatic valves |
| 15 | Chapter card "FIRE" | | | 0:06 | |
| 16 | Combustion macro | N14 0–3.5 crop | 0.5x | 0:07 | flame front, compression |
| 17 | Engine starts | C 0–10 (N00) | 1x on flames, 0.75x between (~12 s) + **corner telemetry** | 0:13 | start-up, oil pressure |
| 18 | Rod & crank macro | N14 3.5–10 crop | 0.5x | 0:13 | rod loads at 13,000 rpm |
| 19 | Crank & torsional wave | C 13–20 (crop favouring the crank) | 0.5x + 5 s hold + telemetry | 0:19 | crank torsion, dampers |
| 20 | Chapter card "DRIVE" | | | 0:06 | |
| 21 | Clutch & gearbox | C 20–24.2 | 0.5x + 4 s hold | 0:12 | carbon clutch, seamless shift |
| 22 | Driveshaft | dissolve over C 24.2–25.8, then 25.8–30.4 | 0.5x | 0:12 | diff, driveshafts |
| 23 | Chapter card "HEAT" | | | 0:06 | |
| 24 | Cooling | dissolve over C 30.4–31.9, then N07 31.9–36 | 0.5x + telemetry (water temp) | 0:11 | radiators, coolant flow |
| 25 | Exhaust & sound | N00 35–41 (skip 32–35 rings, or 2 s at 1x) | 0.75x | 0:08 | header lengths, the scream |
| 26 | Reassembly | V2 105–109 (N02 reversed) | 0.5x | 0:08 | |
| 27 | Finished car | N13 5.5–7.5 (side slide, clean livery) | 1x + 2 s hold | 0:04 | |
| 28 | End card | BYTEFLARE end card | | 0:08 | |
| | **Total** | | | **≈ 5:27** | |

**Getting from about 5½ to 12+ minutes without repeating footage.** There is not enough distinct clean footage. The remaining ~6.5 minutes can only come from these, in order of preference:
1. **Regenerate 6–8 new clips** (section 5), each about 8–10 s → about 2–3 minutes of new material after slow-mo. This is the recommended path for a "BBC-standard" piece.
2. **Narrated explainer holds**: freeze frames with slow pushes, callouts and animated diagrams drawn in our own code (cutaway schematics, a firing-order animation, a 12-cylinder bank diagram). About 30–45 s per chapter × 6 chapters = 3–4.5 min. Code-made diagrams can also show the correct 12-cylinder layout that the AI footage gets wrong.
3. Spec/stat cards and chapter intros, with the end card and credits: about 1 min.
4. Using the CAUTION shots (N04 14–18, N07 36–40, C 10–13, N17 31.9–34) at 1x only: +20 s.
Do **not** reach 12 minutes by 0.25x slow-mo on 720p AI footage (smearing, judder, softness) or by reusing the same shots.

---------------------------------------------------------------------------------------------------
## 4. Consistency matrix

| Identity | Clips | Body | Native wordmark | 01 / V12-3500 | Engine shown | Set | Real-brand marks | Can sit with |
|---|---|---|---|---|---|---|---|---|
| **V2 studio car** | N02, N04/N12/D 0–10.8, V2 | red over black, halo, slick tyres, no stripes | none (pseudo-logos; V2 adds a flat decal) | no / no | V12 in chassis (N02); V10 after N04 10.9; inline-4 (D); 4-piston (N04 33–41) | dark tiled studio, red lasers | none | chain C (same studio and engine look), N16 car, N17 bodywork (until 34 s) |
| Chain C engine | N00/N06/N07/N17/N08/N10/N19 | engine only to 31 s | — | — | V10-ish | dark studio, slightly greener grade | N17 PIRELLI (34+), N06 yellow-band tyres | V2 car |
| N06 end car | N06 32–41 | matte black/grey | none | no | — | dark studio | Pirelli-style yellow bands | nothing (identity break) |
| N17 end car | N17 34–41 | red/grey split | none | no | — | dark studio | **PIRELLI** | nothing (DROP) |
| **K garage car** | N15/N01/N03/N09/N11/N18 | red, black carbon, modern 2022+ shape | **yes, BYTEFLARE / RACING** (rear wing "BYT=FLARE") | 01 yes / V12-3500 not legible | V8 | concrete garage, ceiling lights | **Ferrari shield + "Carre…" from 8.5 s**; "ZERO"-like tyre text | N13 |
| **N13 car** | N13 | same livery family as K | **yes** (nose garbled at 8–10 s) | 01 yes | — | garage → night track | gantry pseudo-sponsors | K chain |
| HUD lab | N05/N14/N16 | — / plain red car (N16) | garbled "RYTEPLAGE" HUD text | — | single cylinder / V8 | grey lab grid | none | after cropping: macro inserts anywhere |

**Same livery?** K = N13: yes. V2 ≠ K/N13: different paint pattern, no native text, different era of bodywork, different set and engine. Joining them needs a motivated break (chapter card, set change) or regeneration.

---------------------------------------------------------------------------------------------------
## 5. Unavoidable issues (need regeneration) with one-line prompts

Shared style suffix for all prompts: *"dark graphite tiled studio, red laser guide lines, cinematic 35mm, slow motion-control camera, 24 fps, photoreal, no text, no logos except the BYTEFLARE livery, no watermark."*

| # | Issue | Regeneration prompt |
|---|---|---|
| R1 | V2 car has no native livery; the start does not match N13 | "The BYTEFLARE RACING 01 Formula 1 car (glossy red body, black carbon floor, large white BYTEFLARE on the sidepod and rear wing, white 01 on the nose) on a turntable in a dark studio; slow 3/4 orbit, no text other than BYTEFLARE and 01." (use the owner's livery image as a reference frame) |
| R2 | Bodywork split in the matching livery | "Same BYTEFLARE 01 car; the red engine cover and sidepods lift straight up along red laser lines, revealing a 3.5-litre V12 with two banks of six chrome intake trumpets, twelve in total." |
| R3 | V10 engine in all close-ups after N04 10.9 s | "Close slow orbit of a 1990s 3.5-litre Formula 1 V12, two cylinder banks of six at 65 degrees, exactly twelve polished intake trumpets in two rows of six, six coil packs per bank, gearbox at the rear only." |
| R4 | D inline-4 / N04 4-piston front cutaway | "Front-on cutaway of the same V12: both banks sectioned, six pistons visible in each bank forming a V, crankshaft below, gold oil galleries, cylinders firing in sequence." |
| R5 | Crank side cutaway shows 5 pistons | "Side cutaway of one bank of the V12 showing six pistons and connecting rods on a long crankshaft, cyan torsional wave travelling along the crank." |
| R6 | Reassembly endings (N06 black car, N17 PIRELLI car) | "Parts fly back together into the BYTEFLARE RACING 01 car in the dark studio, ending on a 3/4 rear hero shot, plain black tyres with no sidewall text." |
| R7 | K-chain teardown (Ferrari shield, V8) | "BYTEFLARE 01 car in a concrete garage under ceiling lights; bodywork lifts to reveal a V12 with twelve trumpets; no badges or shields of any kind on the bodywork or chassis." |
| R8 | Clean "inside" macros without HUD | "Macro shot inside one cylinder of a racing V12: intake air enters past the valves, injector spray, spark, flame front; dark background, no user interface, no text." |
| R9 | N13 nose garble / gantry banners (ending) | "BYTEFLARE 01 car in the garage, exhaust flame and light smoke, then a slow push to the nose showing a clean white 01; no track, no banners." |

Not regenerable but **fixable without visible patchwork**: sparkle removal on all raw clips (dark floor); blur of the distant N13 gantry banners (3–5 s); cropping the HUD clips; dropping morph frames (N04 25.3–26.0, D 31.2–32.3, N00 24.2–25.8 / 30.4–31.9, N09 30–30.6, N05 4.5–5.8).
**Not fixable without patchwork:** Ferrari shields (K 8.5 s+), PIRELLI (N17 34+), cylinder counts anywhere, the double gearbox (N04 14–18), the N02 pseudo-logos without the existing soft patches.

---------------------------------------------------------------------------------------------------
## 6. Upload-checklist notes (CLAUDE.md) relevant to the edit
1. AI disclosure: **required** (all footage is Gemini/Veo).
2. Sparkle: present in all raw clips; already removed in V2.
3. Branding: real-brand marks are listed above and must be dropped. The pasted V2 decals are "our" branding but are flat overlays.
4–5. Audio: not audited here (sources are video only).
6. Run the verify sub-agent again on the final render.

## Evidence index
`sheets/*.jpg` (1 fps contact sheets for every clip, `dense_*` at 4 fps), `g_shield_onset.png`, `g_Kcrops.png`, `g_brand_evidence.png`, `g_K0.png`, `g_K1.png`, `g_K2.png`, `g_N04_late.png`, `g_N04_ign.png`, `g_D_N00a.png`, `g_N00b.png`, `g_end1.png`, `g_end2.png`, `g_N13.png`, `g_N16.png`, `g_chassis_engine.png`, `c_*` crops (named by clip_time_subject), `qc.txt`, `tools/*.py`.
