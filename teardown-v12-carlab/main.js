// Car lab: a static review of the BYTEFLARE F1 car (car.js) from fixed angles, one per second, then split.
import {runSim} from 'teardown-kit/runtime.js';
import {buildCar} from '../teardown-v12/car.js';
import {createStage} from '../teardown-v12/stage.js';

const W = 720;
const H = 1280;
const DEFAULTS = {duration: 10, fps: 30, theme: 'light', hud: {enabled: false, title: 'carlab', subtitle: ''}, director: {enabled: false}, watermark: ''};
const D2R = Math.PI / 180;
const C = {tx: 0, ty: 0.12, tz: 0.95};
const VIEWS = [
  {...C, az: 38 * D2R, el: 9 * D2R, d: 13.5}, // front 3/4
  {...C, ty: 0.25, az: 90 * D2R, el: 2 * D2R, d: 17.5}, // side
  {...C, az: 35 * D2R, el: 55 * D2R, d: 15}, // top-down 3/4
  {...C, az: 145 * D2R, el: 13 * D2R, d: 13.5}, // rear 3/4
  {...C, ty: 0.2, az: 0, el: 3 * D2R, d: 11}, // head-on front
  {...C, ty: 0.4, tz: 0.6, az: 40 * D2R, el: 18 * D2R, d: 16}, // split
  // close-ups for detail checks (not part of the six-view sheet)
  {tx: 0, ty: 0.15, tz: 2.6, az: 50 * D2R, el: 14 * D2R, d: 5.2}, // nose and front wing
  {tx: 0, ty: 0.3, tz: 0.6, az: 62 * D2R, el: 16 * D2R, d: 5.2}, // cockpit, pod, cover
  {tx: 0, ty: 0.2, tz: -1.1, az: 150 * D2R, el: 10 * D2R, d: 5.2}, // rear wing, diffuser
  {tx: 0, ty: 0.25, tz: 0.6, az: 90 * D2R, el: 0, d: 9}, // side, mid
];

runSim(DEFAULTS, async ({canvas, capture}) => {
  const st = createStage({canvas, fov: 34});
  const resize = () => st.resize(W, H, capture ? devicePixelRatio || 1 : Math.min(devicePixelRatio || 1, 2));
  resize();
  Object.assign(st.sun.shadow.camera, {left: -4, right: 4, top: 4, bottom: -4, far: 14});
  st.sun.shadow.camera.updateProjectionMatrix();
  const car = await buildCar('BYTEFLARE');
  st.scene.add(car.root);
  let tris = 0;
  car.root.traverse((o) => {
    if (o.isMesh) tris += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;
  });
  console.error('car triangles', tris);
  car.parts.forEach((p) =>
    p.obj.traverse((o) => {
      if (o.isMesh && [...o.geometry.attributes.position.array].some((v) => !Number.isFinite(v))) console.error('NaN in', p.name, o.geometry.type, o.position.toArray());
    }),
  );
  const home = car.parts.map((p) => ({p, pos: p.obj.position.clone()}));
  return {
    resize,
    render(t) {
      st.lights(1);
      const i = Math.min(VIEWS.length - 1, Math.floor(t + 1e-3));
      const k = i === 5 ? 1 : 0; // only the split view
      for (const {p, pos} of home) {
        p.obj.position.copy(pos).addScaledVector(p.dir, k);
        p.obj.rotation.set(p.rot[0] * k, p.rot[1] * k, p.rot[2] * k);
      }
      st.frame(30, 0, 5000, {...VIEWS[i], sy: 0, up: [0, 1, 0]});
      return {};
    },
  };
});
