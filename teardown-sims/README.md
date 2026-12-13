# Teardown sims

Machine simulators built with the open-source [teardown](https://github.com/elvarofficial/teardown) skill.

| Folder | What it is |
|---|---|
| `scorpion-*` | Telson SC-8 robotic scorpion, v1 (film + interactive live page) |
| `scorpion2-*` | Telson SC-8 v2: denser machined detail, tail loop and cameras matched to the reference GIF |
| `saucer-*` | Halo SD-1 mechanical flying saucer, look-development stills. Rev B (current): hovering, halo ring, gimbal nacelles, gyro core, gravity drive. Rev A renders kept in `renders/saucer-*.png` |
| `renders/` | Review renders: saucer stills, scorpion v2 beat sheet |

## Build

These folders import the kit as `../kit/…`, so they run from inside a teardown clone:

```sh
git clone https://github.com/elvarofficial/teardown && cd teardown && npm install
cp -r ../teardown-sims/{scorpion*,saucer*} sims/
node sims/build.mjs scorpion2-live            # → teardown-out/dist/scorpion2-live.html
CHROMIUM=/opt/pw-browsers/chromium node sims/capture.mjs saucer-still --dpr 1.5 --still 0.5 --out teardown-out/saucer.png
```
