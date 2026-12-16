// The BYTEFLARE V12 teaser, 55 s, cut like a film trailer: title cards on black, a dark stage where only a moving
// white key and a red rim light find the car and the engine, a hard drop into a fast montage, a hero shot at full
// revs and the title. Every shot is a pure function of t, so any frame renders on its own.
import {runSim} from 'teardown-kit/runtime.js';
import * as THREE from 'three';
import {buildCar} from '../teardown-v12/car.js';
import {blurSamples, shownDps} from '../teardown-v12/kin.js';
import {createStage} from '../teardown-v12/stage.js';
import {clamp01, mix, smoother} from '../teardown-v12/timing.js';

const W = 720;
const H = 1280;
const DUR = 55;
const DEFAULTS = {duration: DUR, fps: 30, theme: 'light', hud: {enabled: false, title: 'v12t', subtitle: ''}, director: {enabled: false}, watermark: ''};
const D2R = Math.PI / 180;
const expoOut = (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp01(x)));
const lin = (t, a, b) => clamp01((t - a) / (b - a));

// ------------------------------------------------------------ the cut
// kind: card (black, text) | car (the whole car, engine inside) | eng (the engine alone)
// each shot: cam(u) with u 0..1 through the shot, key/rim light placement, rpm, explode, section cut
const ENG_T = {tx: 0, ty: 0.12, tz: 0};
const SHOTS = [
  {t: [0, 3.2], kind: 'card', k: 'BYTEFLARE', m: 'PRESENTS', size: 58},
  {
    // the car in the dark: a thin white blade of light runs along its flank
    t: [3.2, 8.2], kind: 'car', rpm: 0,
    cam: (u) => ({tx: 0, ty: 0.15, tz: 0.9, az: mix(58, 44, u), el: mix(3, 6, u), d: mix(5.6, 5.0, u)}),
    key: (u) => ({p: [3.2, 1.0, mix(4.6, -2.6, u)], q: [0.5, 0.15, mix(3.6, -1.8, u)], i: 160, a: 0.2}),
    rim: () => ({p: [-2.4, 3.0, -3.0], q: [0, 0.2, 0.8], i: 60}),
    amb: 0.1, refl: 0.9,
  },
  {t: [8.2, 10.0], kind: 'card', k: '', m: 'ONE ENGINE.', size: 76},
  {
    // macro down the row of twelve intake trumpets, the red rim grazing their lips
    t: [10.0, 14.6], kind: 'eng', rpm: 0,
    cam: (u) => ({tx: 0, ty: 0.36, tz: mix(0.28, -0.22, u), az: 18, el: mix(22, 30, u), d: mix(0.62, 0.5, u)}),
    key: (u) => ({p: [0.9, 1.1, mix(0.9, -0.7, u)], q: [0, 0.32, mix(0.3, -0.3, u)], i: 26, a: 0.22}),
    rim: () => ({p: [-1.2, 1.4, -1.4], q: [0, 0.3, 0], i: 30}),
    amb: 0.06,
  },
  {t: [14.6, 16.2], kind: 'card', k: '', m: 'TWELVE CYLINDERS.', size: 70},
  {
    // time frozen: the car hangs in pieces round its engine, the camera drifts through
    t: [16.2, 20.6], kind: 'car', rpm: 0, split: 1,
    cam: (u) => ({tx: 0, ty: 0.2, tz: 0.8, az: mix(22, 62, smoother(u)), el: mix(10, 16, u), d: mix(8.2, 7.4, u)}),
    key: (u) => ({p: [mix(4, 1, u), 4, 5], q: [0, 0.2, 0.8], i: 260, a: 0.45}),
    rim: () => ({p: [-2, 3.4, -4.2], q: [0, 0.2, 0.6], i: 90}),
    amb: 0.16, refl: 0.9,
  },
  {t: [20.6, 22.2], kind: 'card', k: '', m: '13,000 RPM.', size: 84},
  {
    // silence: one cylinder, cut open; it fires once, in slow motion
    t: [22.2, 24.6], kind: 'eng', cut: 130, theta: (u) => 300 + 140 * u,
    cam: (u) => ({tx: 0.06, ty: 0.2, tz: 0.13, az: mix(-8, -2, u), el: mix(4, 8, u), d: mix(0.62, 0.52, u)}),
    key: () => ({p: [0.6, 0.9, 1.4], q: [0.06, 0.2, 0.13], i: 22, a: 0.3}),
    rim: () => ({p: [-1.4, 1.2, -0.8], q: [0, 0.2, 0], i: 30}),
    amb: 0.08,
  },
  {t: [24.6, 25.0], kind: 'card', k: '', m: '', size: 10},
  // ---- the drop: a fast montage at full noise
  {t: [25.0, 26.3], kind: 'eng', rpm: 1600, cut: 130, cam: (u) => ({...ENG_T, ty: 0.02, az: mix(-24, -8, u), el: mix(-6, 2, u), d: mix(0.9, 0.75, u)}), key: () => ({p: [1, 0.4, 1.4], q: [0, 0, 0], i: 30, a: 0.4}), rim: () => ({p: [-1.4, 1.2, -1], q: [0, 0.1, 0], i: 40}), amb: 0.1},
  {t: [26.3, 27.4], kind: 'eng', rpm: 9000, ex: (u) => expoOut(u * 1.4), cam: (u) => ({...ENG_T, az: 38, el: 20, d: mix(2.2, 2.6, u)}), key: () => ({p: [1.6, 2.4, 2], q: [0, 0.1, 0], i: 60, a: 0.5}), rim: () => ({p: [-1.6, 2, -2], q: [0, 0.1, 0], i: 50}), amb: 0.14},
  {t: [27.4, 28.6], kind: 'eng', rpm: 13000, cut: 130, cam: (u) => ({...ENG_T, az: mix(4, -4, u), el: 6, d: mix(1.55, 1.4, u)}), key: () => ({p: [0.4, 1.4, 2.2], q: [0, 0.1, 0], i: 50, a: 0.45}), rim: () => ({p: [0, 2, -2], q: [0, 0.1, 0], i: 40}), amb: 0.1},
  {t: [28.6, 29.6], kind: 'car', rpm: 0, cam: (u) => ({tx: 0, ty: 0.2, tz: 1.3, az: mix(14, 40, u), el: 3, d: mix(4.2, 3.8, u)}), key: () => ({p: [2.6, 2.2, 5], q: [0, 0.2, 1.4], i: 220, a: 0.45}), rim: () => ({p: [-2.4, 2.8, -1], q: [0, 0.2, 1], i: 80}), amb: 0.14, refl: 0.9, blur: 3},
  {t: [29.6, 31.0], kind: 'eng', rpm: 1600, cut: 130, cam: (u) => ({tx: 0.06, ty: 0.22, tz: 0.13, az: mix(10, -6, u), el: 10, d: mix(0.6, 0.5, u)}), key: () => ({p: [0.6, 0.9, 1.4], q: [0.06, 0.2, 0.13], i: 26, a: 0.3}), rim: () => ({p: [-1.4, 1.2, -0.8], q: [0, 0.2, 0], i: 34}), amb: 0.08},
  {t: [31.0, 32.4], kind: 'eng', rpm: 13000, cam: (u) => ({...ENG_T, ty: 0.3, az: mix(80, 100, u), el: 64, d: mix(1.5, 1.3, u)}), key: () => ({p: [1.2, 2.2, 1], q: [0, 0.2, 0], i: 50, a: 0.5}), rim: () => ({p: [-1.4, 1.4, -1.6], q: [0, 0.2, 0], i: 44}), amb: 0.1, shake: 1},
  {t: [32.4, 33.6], kind: 'eng', rpm: 13000, cam: (u) => ({...ENG_T, az: mix(200, 186, u), el: 12, d: mix(1.5, 1.35, u)}), key: () => ({p: [-1, 1, -2], q: [0, 0, 0], i: 40, a: 0.5}), rim: () => ({p: [1.4, 1.6, 1.6], q: [0, 0.1, 0], i: 44}), amb: 0.1, shake: 1},
  {t: [33.6, 35.0], kind: 'eng', rpm: 13000, cut: 130, cam: (u) => ({...ENG_T, az: mix(-36, -28, u), el: 14, d: mix(1.7, 1.5, u)}), key: () => ({p: [1.2, 1.6, 2], q: [0, 0.1, 0], i: 50, a: 0.45}), rim: () => ({p: [-1.2, 2, -1.6], q: [0, 0.1, 0], i: 44}), amb: 0.1, shake: 1},
  {t: [35.0, 36.3], kind: 'car', rpm: 0, cam: (u) => ({tx: 0, ty: 0.45, tz: -1.2, az: mix(150, 176, u), el: mix(8, 13, u), d: mix(3.8, 3.4, u)}), key: () => ({p: [-2.6, 3, -5], q: [0, 0.4, -1.6], i: 240, a: 0.45}), rim: () => ({p: [2.4, 2.8, 0.5], q: [0, 0.4, -1.4], i: 90}), amb: 0.14, refl: 0.9},
  {t: [36.3, 38.0], kind: 'eng', rpm: 9000, ex: (u) => 1 - smoother(lin(u, 0, 0.55)), cam: (u) => ({...ENG_T, az: 34, el: 18, d: mix(2.8, 2.3, u)}), key: () => ({p: [1.6, 2.4, 2], q: [0, 0.1, 0], i: 60, a: 0.5}), rim: () => ({p: [-1.6, 2, -2], q: [0, 0.1, 0], i: 50}), amb: 0.14},
  {
    // the hero: the whole engine at full revs, a slow low orbit, the light pulsing with the firing
    t: [38.0, 45.0], kind: 'eng', rpm: 13000, shake: 0.7,
    cam: (u) => ({...ENG_T, az: mix(-40, 20, u), el: mix(4, 12, u), d: mix(2.0, 1.75, u)}),
    key: (u) => ({p: [mix(1.8, -0.4, u), 1.6, 2.2], q: [0, 0.1, 0], i: 46, a: 0.5}),
    rim: () => ({p: [-1.4, 2.4, -2.0], q: [0, 0.15, 0], i: 60}),
    amb: 0.12,
  },
  {
    // the title over the engine's silhouette, lit only from behind
    t: [45.0, 50.0], kind: 'eng', rpm: 4000, title: true,
    cam: (u) => ({...ENG_T, az: 0, el: 6, d: mix(2.3, 2.1, u)}),
    key: () => ({p: [0, 1, 2], q: [0, 0.1, 0], i: 0, a: 0.4}),
    rim: (u) => ({p: [0, 1.4, -2.2], q: [0, 0.15, 0], i: 70 * smoother(u * 2)}),
    amb: 0.0,
  },
  {t: [50.0, 55.0], kind: 'card', k: 'THE FULL TEARDOWN', m: 'COMING SOON', size: 72},
];

const CSS = `
.tv{position:absolute;left:0;top:0;width:${W}px;height:${H}px;transform-origin:0 0;pointer-events:none;font-family:Inter,sans-serif;color:#f2f1ee}
.tv .blk{position:absolute;inset:0;background:#000}
.tv .card{position:absolute;left:0;right:0;top:50%;transform:translateY(-50%);text-align:center}
.tv .card .k{font:600 26px 'JetBrains Mono',monospace;letter-spacing:.42em;color:#e3172c;margin-bottom:18px}
.tv .card .m{font-weight:800;letter-spacing:.16em;line-height:1.05;padding:0 40px}
.tv .ttl{position:absolute;left:0;right:0;top:66%;text-align:center}
.tv .ttl .b{font-weight:900;font-size:92px;letter-spacing:.08em;color:#f4f3f0}
.tv .ttl .v{font-weight:900;font-size:120px;letter-spacing:.04em;color:#e3172c;margin-top:-6px}
.tv .ttl .s{font:600 20px 'JetBrains Mono',monospace;letter-spacing:.38em;color:rgba(242,241,238,.7);margin-top:8px}
`;

export function makeTrailer() {
  return async ({canvas, capture}) => {
    const st = createStage({canvas, fov: 30});
    const resize = () => st.resize(W, H, capture ? devicePixelRatio || 1 : Math.min(devicePixelRatio || 1, 2));
    resize();
    Object.assign(st.sun.shadow.camera, {left: -4, right: 4, top: 4, bottom: -4, far: 14});
    st.sun.shadow.camera.updateProjectionMatrix();
    const car = await buildCar('BYTEFLARE');
    st.scene.add(car.root);
    const home = car.parts.map((p) => ({p, pos: p.obj.position.clone()}));
    // spinning wheels: each wheel's meshes move onto a hub pivot at the axle, so the hub can roll about x
    const hubs = [];
    for (const p of car.parts.filter((q) => /^w[FR][LR]$/.test(q.name))) {
      const box = new THREE.Box3().setFromObject(p.obj);
      const c = box.getCenter(new THREE.Vector3());
      const hub = new THREE.Group();
      hub.position.copy(c);
      for (const ch of [...p.obj.children]) {
        ch.position.sub(c);
        hub.add(ch);
      }
      p.obj.add(hub);
      hubs.push(hub);
    }
    // a glossy dark studio floor under the car: it catches the key light as a pool and mirrors the bodywork softly
    const floor = new THREE.Mesh(new THREE.CircleGeometry(30, 96), new THREE.MeshStandardMaterial({color: '#2a2b2e', roughness: 0.32, metalness: 0.0, envMapIntensity: 0.6}));
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -0.247;
    floor.receiveShadow = true;
    st.scene.add(floor);
    const key = new THREE.SpotLight('#ffffff', 0, 0, 0.2, 0.7, 2);
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    const rim = new THREE.SpotLight('#ff3022', 0, 0, 0.6, 0.8, 2);
    // a soft white beauty light that rides with the camera, up and to one side: it lifts the satin-black parts out of
    // the dark without flattening the red rim (the trailer's dull shots were lit by the key and rim alone)
    const fill = new THREE.SpotLight('#f2f4ff', 0, 0, 0.5, 1.0, 2);
    st.scene.add(fill, fill.target);
    st.scene.add(key, key.target, rim, rim.target);
    const css = document.createElement('style');
    css.textContent = CSS;
    document.head.appendChild(css);
    const ov = document.createElement('div');
    ov.className = 'tv';
    ov.innerHTML = '<div class="blk"></div><div class="card"><div class="k"></div><div class="m"></div></div><div class="ttl"><div class="b">BYTEFLARE</div><div class="v">V12</div><div class="s">3.5 L · 60° · 13,000 RPM</div></div>';
    document.getElementById('app').appendChild(ov);
    const fit = () => (ov.style.transform = `scale(${innerWidth / W})`);
    addEventListener('resize', fit);
    fit();
    const q = (s) => ov.querySelector(s);
    const ui = {blk: q('.blk'), card: q('.card'), k: q('.card .k'), m: q('.card .m'), ttl: q('.ttl')};
    const setL = (L, o) => {
      L.position.set(...o.p);
      L.target.position.set(...o.q);
      L.intensity = o.i;
      if (o.a) L.angle = o.a;
    };
    return {
      resize,
      render(t) {
        const s = SHOTS.find((x) => t >= x.t[0] && t < x.t[1]) || SHOTS[SHOTS.length - 1];
        const u = clamp01((t - s.t[0]) / (s.t[1] - s.t[0]));
        if (s.kind === 'card') {
          ui.blk.style.opacity = 1;
          ui.ttl.style.opacity = 0;
          const inn = expoOut(u * (s.t[1] - s.t[0]) / 0.7);
          const op = Math.min(smoother((t - s.t[0]) / 0.45), clamp01((s.t[1] - t) / 0.3));
          ui.k.textContent = s.k;
          ui.m.textContent = s.m;
          ui.m.style.fontSize = `${s.size}px`;
          ui.card.style.opacity = op;
          // a slow push on the letters, like a trailer card
          ui.card.style.transform = `translateY(-50%) scale(${1.06 - 0.06 * inn + 0.03 * u})`;
          st.lights(0);
          st.renderer.setClearColor('#000');
          return {};
        }
        ui.blk.style.opacity = 0;
        ui.card.style.opacity = 0;
        ui.ttl.style.opacity = s.title ? smoother(lin(u, 0.25, 0.55)) : 0;
        ui.ttl.style.transform = s.title ? `scale(${1.04 - 0.04 * smoother(u)})` : '';
        st.lights(s.title ? s.amb : Math.max(s.amb, 0.15));
        st.scene.backgroundIntensity = s.kind === 'car' ? 0.1 : 0.03; // a grey studio behind the car, near-black behind the engine
        floor.visible = s.kind === 'car' && !s.split;
        if (!s.title) st.scene.environmentIntensity = Math.max(st.scene.environmentIntensity, 0.2);
        if (s.refl) st.scene.environmentIntensity = 0.35; // the car's black paint needs something to reflect
        car.root.visible = s.kind === 'car';
        car.root.traverse((o) => {
          if (o.material && o.material.envMapIntensity !== undefined) o.material.envMapIntensity = s.refl || Math.max(0.25, s.amb * 3);
        });
        const sp = s.split || 0;
        for (const {p, pos} of home) {
          p.obj.position.copy(pos).addScaledVector(p.dir, sp * 0.9);
          p.obj.rotation.set(p.rot[0] * sp * 0.9, p.rot[1] * sp * 0.9, p.rot[2] * sp * 0.9);
          if (p.name === 'floor') p.obj.visible = sp === 0;
        }
        setL(key, s.key(u));
        setL(rim, s.rim(u));
        key.intensity *= 1.6;
        rim.intensity *= 1.35;
        const rpm = s.rpm || 0;
        // the crank: free-running at the shot's rpm (shown rate), or posed by the shot
        const dps = rpm > 0 ? shownDps(rpm) : 0;
        const th0 = s.theta ? s.theta(u) : 330 + dps * (t - s.t[0]);
        const ex = s.ex ? s.ex(u) : 0;
        const cut = s.cut || 5000;
        const cam0 = s.cam(u);
        const sh = (s.shake || 0) * 0.5;
        const cam = {
          ...cam0,
          az: (cam0.az + sh * (Math.sin(t * 61.3) * 0.6 + Math.sin(t * 37.1) * 0.4)) * D2R,
          el: (cam0.el + sh * (Math.sin(t * 53.7) * 0.6 + Math.sin(t * 29.3) * 0.4)) * D2R,
          sy: 0,
          up: [0, 1, 0],
        };
        {
          const fa = cam.az + 38 * D2R;
          const fe = Math.min(cam.el + 26 * D2R, 80 * D2R);
          const fd = cam0.d * 1.05;
          fill.position.set(cam0.tx + fd * Math.cos(fe) * Math.sin(fa), cam0.ty + fd * Math.sin(fe), cam0.tz + fd * Math.cos(fe) * Math.cos(fa));
          fill.target.position.set(cam0.tx, cam0.ty, cam0.tz);
          fill.intensity = s.title || s.nofill ? 0 : (s.kind === 'car' ? 4.5 : 6) * fd * fd;
        }
        // the rim breathes with the firing at revs
        if (rpm > 5000) rim.intensity *= 0.85 + 0.15 * Math.sin(t * 47);
        const spin = (tt) => {
          for (const h of hubs) h.rotation.x = (s.kind === 'car' && !s.split ? 2 * Math.PI * 2.2 : 0) * tt;
        };
        spin(t);
        if (s.kind === 'car' && !s.split && !s.blur) {
          // three sub-frames so the tyre lettering smears like a real wheel at speed
          st.blur(3, (f) => {
            spin(t + (f - 0.5) / 30);
            st.frame(th0, ex, cut, cam);
          });
          return {};
        }
        if (s.blur) {
          const dt = 1 / 30;
          st.blur(s.blur, (f) => (spin(t + (f - 0.5) / 30), st.frame(th0, ex, cut, {...cam, ...(() => {
            const c2 = s.cam(clamp01((t - dt * 0.5 + f * dt - s.t[0]) / (s.t[1] - s.t[0])));
            return {tx: c2.tx, ty: c2.ty, tz: c2.tz, az: c2.az * D2R, el: c2.el * D2R, d: c2.d};
          })()})));
        } else st.blur(blurSamples(dps), (f) => st.frame(th0 - dps * (0.5 - f) * 0.5 / 30, ex, cut, cam));
        return {};
      },
    };
  };
}

runSim(DEFAULTS, makeTrailer());
