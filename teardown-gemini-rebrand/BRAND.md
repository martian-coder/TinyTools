# BYTEFLARE brand kit (V12 teardown series)

One look across thumbnails, title cards, the car and the video overlays. It is drawn from the
three approved thumbnail designs (`thumbnails/byteflare-thumb-1..3.png`) and the existing video
watermark.

## Names
- **Channel / mark:** BYTEFLARE. It is always written in capitals, as one word.
- **Team name** (in-world, on the car and title cards): **BYTEFLARE RACING**.
- **Car:** chassis **01**, engine unit **V12-3500**. Use these exact strings everywhere.
- **Series line** for the top-left kicker on cards: `BYTEFLARE RACING | TECHNICAL DOCUMENTARY`.

## Colour
| Role | Hex | Use |
|---|---|---|
| BYTEFLARE red | `#E3172C` (227,23,44) | watermark, underline slash, car body, highlights |
| White | `#F0F0F0` | wordmark on the car, titles |
| Gold accent | `#D9A441` | second title line, key numbers ("13,000 RPM") |
| Graphite | `#0E1012` to `#22262A` | backgrounds, the studio floor |
| Cyan (diagram only) | `#4FD8FF` | technical callouts and flow lines; never for the logo |

Rule: the logo and badges are red and white only. The teal "BYTEFLARE RACING" badge in
thumbnail 3 is off-palette. Redraw it in red and white the next time that design is used.

## Type
- **Titles:** a condensed heavy sans in capitals, such as Barlow Condensed ExtraBold, which is free (OFL). Until that font file is available here, Inter Display Black with tracking −1% stands in.
- **Kickers, labels and spec lines:** Inter SemiBold in capitals, tracking +8%.
- **Wordmark** (watermark, car decal, end card): Inter ExtraBold in capitals with wide tracking, plus the red slash underline under the car decal and the end card.

## Car livery (must match the thumbnails)
- Red body over a black carbon chassis.
- A large white **BYTEFLARE** on the engine cover and sidepod.
- **BYTEFLARE RACING** on the sidepod.
- **01** on the nose and on the engine cover's rear fin.
- No other sponsor-style badges: AI-generated pseudo-logos are painted out (see `clean_clip.py --erase`).
- Never real brands: no tyre maker names, team logos or sponsor logos.

## Video overlays
- **Watermark:** red BYTEFLARE, top right, at about 88% opacity. It fades out under the end card.
- **End card:** white BYTEFLARE wordmark with a centred red slash, over the finished car.
- **Title and chapter cards:** follow the layout of thumbnails 1 and 2, which reads like a documentary title card.
  - Kicker line, then a two-line title: white line, then gold line.
  - A spec row, e.g. `3.5L V12 • 13,000 RPM • 820 HP • 100% DISASSEMBLED`.
  - A thin rule, then a small mono line: `UNIT: V12-3500 // CHASSIS: 01`.
  - An outlined tag top right: `ENGINEERING SPECIAL`.

## Facts used on screen (keep them identical everywhere)
`3.5L V12` · `13,000 RPM` · `820 HP`. These are plausible figures for an early-1990s 3.5-litre
F1 V12. Present the car as a BYTEFLARE build in that spirit, not as a real team's car. A halo on
a V12-era car is an anachronism that F1 fans will notice. Either accept it as part of the
"modern build" fiction or avoid showing it close up.
