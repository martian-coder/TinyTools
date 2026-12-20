# Regenerate the chapter-2 engine shots (correct V12)

The chapter-2 clips (the engine sliding out of the tub, the scan, the trumpet close-up, the exploded float and
the reassembly) show an **8-trumpet engine with one row of pistons**. That's not a V12, so these shots are left
out of deep-dive v2 for now. Make the four shots below in Gemini / Veo (16:9, 8 s each) and upload them, and
they go back into chapter 2.

Attach the livery reference image (the red BYTEFLARE car) to every prompt.

## The engine description (paste into each prompt)

> A 3.5-litre V12 racing engine: two cylinder banks of six set in a 65-degree V, **twelve** polished intake
> trumpets (six on each bank, two neat rows of six), four overhead camshafts under two cam covers, **twelve**
> pistons (six per bank, angled into the V), a single crankshaft at the bottom, and two six-into-one exhaust
> headers, one on the outer side of each bank, sweeping down and back. The seven-speed gearbox is bolted
> straight behind the engine. Bare machined aluminium and titanium, no text, no logos, no labels and no
> lettering on any engine part.

## Shot 1: out of the car (stressed member)
> [engine description] Night garage, dark concrete floor, overhead strip lights. The red and black BYTEFLARE
> race car from the reference image sits on stands with its engine cover off. The V12 and gearbox lower slowly
> out of the back of the carbon tub on a hoist, showing the engine is part of the car's structure. Slow dolly in,
> cinematic, shallow depth of field. No text or logos anywhere except the white BYTEFLARE lettering on the car.

## Shot 2: the scan
> [engine description] The engine and gearbox rest on the garage floor. A thin red laser scan line sweeps across
> the engine from left to right while the camera orbits slowly around it at a three-quarter angle, clearly
> showing all twelve trumpets in two rows of six.

## Shot 3: exploded view
> [engine description] The engine floats above the garage floor and separates into an exploded view: the
> trumpets and cam covers lift up, the exhaust headers move outward to each side, and the two banks open
> slightly so the twelve pistons are visible: six on the left bank and six on the right, angled into a V,
> above the crankshaft. Slow orbit, every part clearly in its correct place.

## Shot 4: back together
> [engine description] The reverse of shot 1: the V12 and gearbox rise back into the carbon tub of the red
> BYTEFLARE race car and the engine cover settles into place. Slow push-in, cinematic.

### Check before uploading
- Count the trumpets (12) and the pistons (two rows of six in a V).
- No garbled text or logos on parts. If any appears, regenerate or tell Claude where it is.

---

# Update after the v3 scene audit (VERIFY_V3.md)

The v3 audit counted the engine in every clip. Only the opening split (V2 0–10 s) shows a real V12 (two rows of six
trumpets). The other engine shots show a V10 (5 + 5), an inline-4 cutaway, a 4-piston front cutaway or a V8, and the
race-car teardown clips carry a prancing-horse-style shield from 8.5 s. Adding pistons on top of moving AI footage
would look patched, so these shots need regenerating. Each new 8–10 s clip adds about 20 s to the film once slowed down
and narrated, so **6–8 new clips take the documentary from about 4 minutes to 10–12+ minutes** without padding.

Style suffix for every prompt: *dark graphite tiled studio, red laser guide lines, cinematic 35mm, slow motion-control
camera, 24 fps, photoreal, no text, no logos except the BYTEFLARE livery, no watermark.* Attach the livery image.

| # | Replaces | Prompt |
|---|---|---|
| R1 | studio car without the race livery | The BYTEFLARE RACING 01 Formula 1 car (glossy red body, black carbon floor, large white BYTEFLARE on the sidepod and rear wing, white 01 on the nose) on a turntable in a dark studio; slow 3/4 orbit, no text other than BYTEFLARE and 01. |
| R2 | bodywork split in the matching livery | Same BYTEFLARE 01 car; the red engine cover and sidepods lift straight up along red laser lines, revealing a 3.5-litre V12 with two banks of six chrome intake trumpets, twelve in total. |
| R3 | V10 close-ups (orbit, cams, heads) | Close slow orbit of a 1990s 3.5-litre Formula 1 V12, two cylinder banks of six at 65 degrees, exactly twelve polished intake trumpets in two rows of six, six coil packs per bank, gearbox at the rear only. |
| R4 | inline-4 / 4-piston front cutaway | Front-on cutaway of the same V12: both banks sectioned, six pistons visible in each bank forming a V, crankshaft below, gold oil galleries, cylinders firing in sequence. |
| R5 | crank side cutaway with 5 pistons | Side cutaway of one bank of the V12 showing six pistons and connecting rods on a long crankshaft, cyan torsional wave travelling along the crank. |
| R6 | reassembly endings (black car, tyre-brand car) | Parts fly back together into the BYTEFLARE RACING 01 car in the dark studio, ending on a 3/4 rear hero shot, plain black tyres with no sidewall text. |
| R7 | race-car teardown (shield, V8) | BYTEFLARE 01 car in a concrete garage under ceiling lights; bodywork lifts to reveal a V12 with twelve trumpets; no badges or shields of any kind on the bodywork or chassis. |
| R8 | lab macros without HUD | Macro shot inside one cylinder of a racing V12: intake air enters past the valves, injector spray, spark, flame front; dark background, no user interface, no text. |
| R9 | ending close-up | BYTEFLARE 01 car in the garage, exhaust flame and light smoke, then a slow push to the nose showing a clean white 01; no track, no banners. |

Tip: add "plain black tyres, no sidewall lettering" to every prompt that shows the car.
