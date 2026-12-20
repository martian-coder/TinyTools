# BYTEFLARE · INSIDE THE V12: storyboard and narration draft (v1)

Status: for approval before rendering. Picture boards are in `storyboard/board-1..3.jpg`, and the style frames are `storyboard/M1..M7`.

## Source map (37 uploads, 20 unique files)

| Label | Upload(s) | What it is | Use |
|---|---|---|---|
| N04 | 88057d53, efc5314a, dbab3228, ba7a5623 | identical to old A | already in v2 |
| N12 | 30c1bc44, 7dc8e1f8 | old A first 20 s | already in v2 |
| N02 | c5a1e4f3 | identical to old G (intro) | already in v2 |
| N00 / N06 / N07 / N17 | a460a17a / 9de35002 / 142d8910 (+2 copies) / 2c14fd83 (+1) | identical to old J / F / E / C | already in v2 (F, C endings unused) |
| N08, N10, N19 | bb24ef4d (+1), 1ce2bb04 (+1), b30eced9 (+1) | prefixes of the C/E/J chain | already in v2 |
| **K chain** | N15 1b6128ca (10 s) ⊂ N01 4c8b43c5 (20 s) ⊂ N03 96d83652 (30 s) | race-spec BYTEFLARE car: garage reveal, bodywork lifts | **new** |
| K endings | N09 ec31dc60 · N11 ed59f9b8 · N18 15e558e2 (branch at 31.2 s) | scan + exploded engine · trumpet airflow · gearbox off | **new** |
| N13 | a841e461 (+1) | car on track at night | **new** |
| N05 / N14 / N16 | 0136f5e4 (+1) / 7de78dac (+1) / f89965f1 | "teardown lab" simulator: intake + valvetrain / piston + crank oil / fluid circuits + airflow | **new** |

## Structure

The last video (master v2) is kept whole, in order, including its opening where the bodywork splits on the red laser lines. New material goes around it and between its chapters.

| Time | Scene | Source | Overlay |
|---|---|---|---|
| 0:00 | Cold open: night launch | N13 0–5 | engine up, first line over black |
| 0:06 | Title: INSIDE THE V12 | N13 5–10 + card | M1 |
| 0:12 | The split (original opening) | v2 0:00–0:09.6 | labels |
| 0:22 | Engine out | v2 A | M3 labels |
| 0:34 | How it breathes | v2 A air + N11 31–41 | trumpet label, air readout |
| 0:52 | Lab: valvetrain | N05 | M5 clean HUD |
| 1:04 | Heads off, pistons | v2 A/D | M4 maths |
| 1:18 | Lab: piston & crank | N14 | clean HUD |
| 1:30 | Fire | v2 A 33–41 | maths |
| 1:40 | Power path | v2 chain 2 | labels per part |
| 2:12 | Cooling | v2 E + N16 0–5 | temps |
| 2:28 | Air | N16 5–10 + v2 J | airflow labels |
| 2:44 | Back together (original ending) | v2 reversed G | – |
| 2:50 | 02 · CLOSER | card | M2 |
| 2:55 | The reveal | N03 0–15 | logo paint-out (M7) |
| 3:10 | Bodywork rises | N03 15–30 | V12-3500 label |
| 3:25 | Gearbox off | N18 31–40 | gearbox label |
| 3:35 | Exploded engine | N09 31–41 | full labelled hold |
| 3:50 | Back on track | N13 (second half) | M6 telemetry |
| 3:56 | End card | v2 style | – |

The picture runs about 4:00. With narration pauses and label holds, it comes to about 4:45. **To reach 10:00 we need about 5 more minutes of new footage.** The shot list is at the end of this file.

## Clean-up and branding, per clip

- **Gemini sparkle:** removed on every clip with the motion-aligned fill from `clean_clip.py`.
- **K chain and N13 (race-spec car):**
  - Paint out the Ferrari-style yellow shield and the fake sponsor text ("BritonCarre"), on the nose side and the gearbox bulkhead in N18.
  - Paint out the "BYTE ENGINA" text and replace it with a clean `V12-3500`.
  - Paint out the tyre sidewall text, which looks like a real tyre brand.
  - Remove any other small fake badges.
- **Simulator clips (N05, N14, N16):**
  - Every piece of Gemini text is garbled ("RYTEPLAGE", "TULERRED CAM LOGE").
  - The top bar, bottom bar and parts panel are covered by our own HUD.
  - Each in-picture callout is replaced at its own position and time, with correct wording.
  - The mouse pointer and the "render" tag are removed.
- **Car mismatch:** chapter 1 uses the original car and chapter 2 the race-spec car. The chapter card separates them, and the narration says it: "now the race-spec car".

## Narration draft (calm, wonder-first, about 110 words a minute)

Timing marks match the table above. Numbers are checked at the bottom.

**[0:00, over black, then the car]**
Twelve cylinders. Thirteen thousand revolutions every minute. In the time it takes you to blink, this engine has turned over twenty times.

**[0:06, title]**
This is the story of what happens inside.

**[0:12, the split]**
From the outside, a racing car is a single shape, smooth and red. But that shape is only a skin. Lift it away…

**[0:22, engine out]**
…and you find the reason it exists. Three and a half litres. Twelve cylinders in a V. Eight hundred and twenty horsepower, from a block you could almost carry between two people.

**[0:34, breathes]**
Every engine is, first of all, a breathing machine. At full speed this one swallows nearly four hundred litres of air every second, through twelve polished trumpets, each one tuned so the air arrives at exactly the right moment.

**[0:52, lab: valvetrain]**
Above each cylinder, four valves open and close. A cam lobe pushes. A spring pulls back. At thirteen thousand rpm, each valve does this a hundred and eight times a second, and if it is late by a fraction of a millisecond, the piston hits it.

**[1:04, pistons]**
Below the valves, the pistons. Each one travels just five centimetres, but it does it so violently that, at the top of its stroke, it feels around six thousand times the force of gravity.

**[1:18, lab: piston & crank]**
So the engine fights back with oil. A jet sprays the underside of every piston to carry heat away. At the crankshaft, a film of oil thinner than a human hair is all that separates steel from steel.

**[1:30, fire]**
And then, fire. A spark, a flame front racing across the chamber, and pressure that drives the piston down. One thousand three hundred times a second, across the whole engine.

**[1:40, power path]**
That push becomes a twist in the crankshaft, which flexes under every firing. Through the flywheel, the clutch, the gearbox and the driveshafts, the twist travels to the wheels.

**[2:12, cooling]**
Only about a third of the fuel's energy becomes motion. The rest is heat, and that heat has to go somewhere. Water and oil run through the engine and out to the radiators, where the air takes it away.

**[2:28, air]**
Air feeds the engine, cools it, and pushes the car into the ground. In a racing car, air touches everything.

**[2:44, back together]**
Put it back together, and it is a single shape again. But now you know what is inside it.

**[2:50, 02 · CLOSER]**
Now let's go closer, into the race-spec car.

**[2:55, reveal]**
This is BYTEFLARE zero-one. Same idea, the V12 behind the driver, but built to race.

**[3:10, bodywork rises]**
Under the carbon skin, the engine is not just in the car. It is part of the car. It carries the gearbox and the rear suspension. Remove it, and the car is in two pieces.

**[3:25, gearbox]**
Seven gears, changed in a few hundredths of a second.

**[3:35, exploded]**
And here is all of it. Trumpets, cams, valves, pistons, crankshaft, exhaust. Hundreds of parts, each one moving within thousandths of a millimetre of the next, thousands of times a minute. All of it designed by people.

**[3:50, track]**
And when it all works together… this is what it sounds like.

*(Engine at full volume, no voice, then the end card.)*

### Fact check of the numbers

- Firings per cylinder: 13,000 rpm ÷ 60 ÷ 2 = 108 per second. A four-stroke fires every second revolution.
- Firings across the engine: 108 × 12 = 1,300 per second.
- Revolutions in a blink of about 0.1 s: 13,000 ÷ 60 × 0.1 ≈ 22, said as "twenty".
- Air: 3.5 L × 13,000 ÷ 2 ÷ 60 ≈ 379 L/s at 100 % volumetric efficiency, said as "nearly 400".
- Stroke: 50 mm chosen as illustrative. That gives an 86 mm bore for 292 cc per cylinder, which fits 3.5 L ÷ 12.
- Peak piston acceleration: about rω²(1+λ) = 0.025 × 1361² × 1.25 ≈ 58,000 m/s² ≈ 5,900 g, said as "around six thousand".
- Mean piston speed: 21.7 m/s. One revolution takes 4.6 ms.
- Efficiency: "about a third" is typical for naturally aspirated racing engines.
- The car is fictional (BYTEFLARE). No real team is named.

## Shot list to reach 10 minutes (generate in Gemini)

Each shot runs 30–40 s, in the same two looks: the dark studio teardown and the teardown lab simulator.

1. Fuel injection: spray atomising in the trumpet, then into the chamber (lab).
2. Spark and flame front: slow-motion combustion inside one cylinder (lab).
3. Firing order: all 12 cylinders lighting in sequence, seen from above (studio).
4. Exhaust: pulses travelling down equal-length headers, glowing hot (studio).
5. Connecting rod and piston: one assembly exploded, titanium rod (lab).
6. Crankshaft: alone, spinning, with counterweights labelled (studio).
7. Cold start in the garage: mechanics around the car, heaters on, first fire-up (cinematic).
8. Dyno room: engine on a test bench, glowing exhausts, power-curve screen (cinematic).
9. Onboard night lap: cockpit view, wheel, gear lights (cinematic). Feeds the telemetry overlays.
10. Pit-lane launch and a high-speed straight with sparks from the floor (cinematic).

Same rules as before: the BYTEFLARE livery as on the thumbnails, no real logos, and no on-screen text from Gemini (we add our own).
