# V12 teardown (built with Elvar's `teardown` skill kit)

A 60° V12 after the 1991 Honda RA121E. Every part is three.js code; nothing is imported.

| File | Job |
|---|---|
| `kin.js` | The math: 86.5 mm bore, 49.6 mm stroke (3,497.7 cc, checked by hand), 60° vee, six throws 120° apart, even firing every 60°. |
| `engine.js` | The parts in code: block, heads, cam covers, 12 trumpets, injectors, fuel rails, 6-into-1 headers, sump and pumps, timing cover, pistons, rods, crank. `update(theta, explode, cut)` poses them. |
| `stage.js` | Pale studio, soft boxes in the reflections, soft VSM shadow, GTAO; from the kit's V8 stage. |
| `main.js` | The 10 s film: hero shot (0-3 s), explode with labels (3-5.5 s), close and section cut (6.3-7.4 s), pistons and crank running with the firing order lit (to 10 s). |
| `score.py`, `timeline.json` | The procedural soundtrack on the same beats. |
| `renders/` | The reference photo and the review stills. |

## Numbers

- **Verified:** 60° V12, 3,497 cc ([Honda](https://global.honda/en/POWEREDbyHONDA/1991_ra121e/)); 86.5 × 49.6 mm ([Autosport](https://www.autosport.com/f1/news/the-v12-experiment-that-yielded-sennas-final-f1-title-5114776/5114776/)).
- **Assumed** (not published): rod length 112 mm, bore pitch 100 mm, bank stagger 20 mm, compression height 22 mm, primary pipe OD 38 mm, cylinder numbering.

Reference photo: "Honda RA121E engine front Honda Collection Hall" by Morio, Wikimedia Commons, CC BY-SA 3.0.

## Build and render on your own PC

```
npx skills add elvarofficial/teardown -g -a claude-code
cd <installed skill folder> && npm install && npx playwright install chromium
node sims/build.mjs <path>/teardown-v12                 # → teardown-out/dist/teardown-v12.html
node sims/capture.mjs teardown-v12 --size 1600x900 --dpr 1.2 --out teardown-out/v12-silent.mp4
python run_sfx.py <path>/teardown-v12/score.py
ffmpeg -y -i teardown-out/v12-silent.mp4 -i teardown-out/v12-score.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest teardown-out/v12.mp4
```

Pass the build name (`teardown-v12`) to `capture.mjs`, not the `.html` path: a path switches it into a different seek mode.
