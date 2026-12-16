// Paint options for the BYTEFLARE car, in the teaser's dark lighting: t picks the paint (whole seconds 0-4) and the
// view (front three-quarter, side, rear three-quarter at x.0, x.33, x.66).
import {runSim} from 'teardown-kit/runtime.js';
import * as THREE from 'three';
import {buildCar} from '../teardown-v12/car.js';
import {paintCar} from '../teardown-v12/paint.js';
import {createStage} from '../teardown-v12/stage.js';

const W = 720;
const H = 1280;
const D2R = Math.PI / 180;
const PAINTS = [
  null, // as it is: gloss black
  {color: '#8b9099', metalness: 0.75, roughness: 0.26}, // titanium silver
  {color: '#e9e9e5', metalness: 0.05, roughness: 0.22, flake: 0.4}, // pearl white
  {color: '#3c4049', metalness: 0.85, roughness: 0.3}, // graphite metallic
  {color: '#5c0a14', metalness: 0.55, roughness: 0.25}, // deep candy red
];
const VIEWS = [
  {tx: 0, ty: 0.2, tz: 1.0, az: 38, el: 9, d: 6.6},
  {tx: 0, ty: 0.25, tz: 0.8, az: 90, el: 5, d: 7.4},
  {tx: 0, ty: 0.25, tz: 0.5, az: 150, el: 12, d: 6.8},
];

runSim({duration: 5, fps: 30, theme: 'light', hud: {enabled: false, title: 'pl', subtitle: ''}, director: {enabled: false}, watermark: ''}, async ({canvas, capture}) => {
  const st = createStage({canvas, fov: 30});
  const resize = () => st.resize(W, H, capture ? devicePixelRatio || 1 : 1);
  resize();
  Object.assign(st.sun.shadow.camera, {left: -4, right: 4, top: 4, bottom: -4, far: 14});
  st.sun.shadow.camera.updateProjectionMatrix();
  const cars = [];
  for (const p of PAINTS) {
    const car = await buildCar('BYTEFLARE');
    if (p) paintCar(car.root, p);
    car.root.visible = false;
    st.scene.add(car.root);
    cars.push(car);
  }
  const floor = new THREE.Mesh(new THREE.CircleGeometry(30, 96), new THREE.MeshStandardMaterial({color: '#060607', roughness: 0.22, metalness: 0}));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.247;
  floor.receiveShadow = true;
  st.scene.add(floor);
  const key = new THREE.SpotLight('#ffffff', 0, 0, 0.45, 0.7, 2);
  key.castShadow = true;
  const rim = new THREE.SpotLight('#ff3022', 0, 0, 0.6, 0.8, 2);
  const fill = new THREE.SpotLight('#f2f4ff', 0, 0, 0.5, 1.0, 2);
  st.scene.add(key, key.target, rim, rim.target, fill, fill.target);
  st.eng.root.visible = true;
  return {
    resize,
    render(t) {
      const pi = Math.min(PAINTS.length - 1, Math.floor(t));
      const v = VIEWS[Math.min(2, Math.floor((t - pi) * 3))];
      cars.forEach((c, i) => (c.root.visible = i === pi));
      st.lights(0.15);
      st.scene.backgroundIntensity = 0.012;
      st.scene.environmentIntensity = 0.35;
      cars[pi].root.traverse((o) => {
        if (o.material && o.material.envMapIntensity !== undefined) o.material.envMapIntensity = 0.9;
      });
      key.position.set(3.2, 4, 5);
      key.target.position.set(0, 0.2, 0.8);
      key.intensity = 300;
      rim.position.set(-2.4, 3.0, -3.0);
      rim.target.position.set(0, 0.2, 0.8);
      rim.intensity = 90;
      const fa = (v.az + 38) * D2R;
      const fe = (v.el + 26) * D2R;
      const fd = v.d;
      fill.position.set(v.tx + fd * Math.cos(fe) * Math.sin(fa), v.ty + fd * Math.sin(fe), v.tz + fd * Math.cos(fe) * Math.cos(fa));
      fill.target.position.set(v.tx, v.ty, v.tz);
      fill.intensity = 4.5 * fd * fd;
      st.frame(330, 0, 5000, {...v, az: v.az * D2R, el: v.el * D2R, sy: 0, up: [0, 1, 0]});
      return {};
    },
  };
});
