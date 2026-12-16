// The V12's stage, after the teardown kit's V8 stage: a pale grey studio, four soft boxes baked into the environment
// so the satin black and the polished pipes catch long highlights, one sun with a wide soft shadow on an invisible
// floor, GTAO for the creases (with the section plane on its normal material, or the cut half returns as a ghost).
import * as THREE from 'three';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {GTAOPass} from 'three/addons/postprocessing/GTAOPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {Pass} from 'three/addons/postprocessing/Pass.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {buildEngine} from './engine.js';

const V3 = THREE.Vector3;
export const BG = {top: '#f3f3f4', mid: '#e9eaec', low: '#e1e2e5'};
export const MM = 0.001;
export const FLOOR_Y = -0.245;

export function createStage({canvas, fov = 26}) {
  const renderer = new THREE.WebGLRenderer({canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'});
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.VSMShadowMap;
  renderer.localClippingEnabled = true;
  const scene = new THREE.Scene();
  {
    const c = document.createElement('canvas');
    c.width = 4;
    c.height = 512;
    const g = c.getContext('2d');
    const gr = g.createLinearGradient(0, 0, 0, 512);
    gr.addColorStop(0, BG.top);
    gr.addColorStop(0.55, BG.mid);
    gr.addColorStop(1, BG.low);
    g.fillStyle = gr;
    g.fillRect(0, 0, 4, 512);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    scene.background = tex;
  }
  const camera = new THREE.PerspectiveCamera(fov, 16 / 9, 0.05, 30);
  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, {type: THREE.HalfFloatType, samples: 8}));
  composer.addPass(new RenderPass(scene, camera));
  const gtao = new GTAOPass(scene, camera, 4, 4);
  gtao.output = GTAOPass.OUTPUT.Default;
  gtao.blendIntensity = 0.8;
  gtao.updateGtaoMaterial({radius: 0.06, distanceExponent: 1.4, thickness: 0.6, scale: 1.0, samples: 16, distanceFallOff: 1.0, screenSpaceRadius: false});
  gtao.updatePdMaterial({lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 6, rings: 2, samples: 16});
  class Toggle extends Pass {
    constructor(fn) {
      super();
      this.needsSwap = false;
      this.fn = fn;
    }
    render() {
      this.fn();
    }
  }
  composer.addPass(new Toggle(() => (shade.visible = false)));
  composer.addPass(gtao);
  composer.addPass(new Toggle(() => (shade.visible = true)));
  composer.addPass(new OutputPass());

  // the studio the gloss reflects: a big top softbox, two tall side strips, a low front kicker
  {
    const env = new THREE.Scene();
    env.background = new THREE.Color('#d6d7da');
    const box = (w, h, pos, k) => {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({color: new THREE.Color(1, 1, 1).multiplyScalar(k), side: THREE.DoubleSide}));
      m.position.copy(pos);
      m.lookAt(0, 0, 0);
      env.add(m);
    };
    box(12, 12, new V3(0, 14, 2), 2.6);
    box(3, 14, new V3(-12, 4, 6), 3.4);
    box(3, 14, new V3(12, 4, -4), 2.4);
    box(18, 2, new V3(0, 2, 14), 1.7);
    const g = new THREE.Mesh(new THREE.CircleGeometry(40, 32), new THREE.MeshBasicMaterial({color: '#c6c7ca', side: THREE.DoubleSide}));
    g.rotation.x = -Math.PI / 2;
    g.position.y = -2;
    env.add(g);
    const pm = new THREE.PMREMGenerator(renderer);
    scene.environment = pm.fromScene(env, 0.02).texture;
    pm.dispose();
  }
  const sun = new THREE.DirectionalLight('#ffffff', 2.3);
  sun.position.set(-1.4, 3.4, 1.8);
  sun.castShadow = true;
  Object.assign(sun.shadow.camera, {left: -1.5, right: 1.5, top: 1.5, bottom: -1.5, near: 0.5, far: 9});
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.radius = 14;
  sun.shadow.blurSamples = 24;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.002;
  scene.add(sun, sun.target);
  const hemi = new THREE.HemisphereLight('#ffffff', '#cfd0d3', 0.7);
  scene.add(hemi);

  const shade = new THREE.Mesh(new THREE.PlaneGeometry(20, 20), new THREE.ShadowMaterial({color: '#5d636c', opacity: 0.3, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8}));
  shade.rotation.x = -Math.PI / 2;
  shade.position.y = FLOOR_Y;
  shade.receiveShadow = true;
  scene.add(shade);

  const eng = buildEngine();
  eng.root.scale.setScalar(MM);
  scene.add(eng.root);

  const size = {w: 1600, h: 900};
  const resize = (w, h, pr) => {
    size.w = w;
    size.h = h;
    renderer.setPixelRatio(pr);
    renderer.setSize(w, h, false);
    composer.setPixelRatio(pr);
    composer.setSize(w, h);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  // cam: target (tx, ty, tz) in metres, az from +z toward +x and el in radians, d distance in metres
  const frame = (th, ex, cutZ, cam) => {
    eng.update(th, ex, cutZ);
    eng.root.updateMatrixWorld(true);
    // the clip plane lives in world space: the engine is scaled to metres, so the plane is too
    eng.CLIP.constant = cutZ * MM;
    gtao.normalMaterial.clippingPlanes = cutZ < 5e3 ? [eng.CLIP] : null;
    gtao.normalMaterial.needsUpdate = true;
    const {tx, ty, tz, az, el, d} = cam;
    if (cam.up) camera.up.set(cam.up[0], cam.up[1], cam.up[2]).normalize();
    camera.position.set(tx + d * Math.cos(el) * Math.sin(az), ty + d * Math.sin(el), tz + d * Math.cos(el) * Math.cos(az));
    camera.lookAt(tx, ty, tz);
    // sy: shift the picture down by sy overlay pixels (room for captions above), 0 in the landscape film
    if (cam.sy) camera.setViewOffset(size.w, size.h, 0, -cam.sy, size.w, size.h);
    else camera.clearViewOffset();
    camera.updateMatrixWorld();
    composer.render();
  };
  const pv = new V3();
  /** engine-space millimetres to overlay pixels, or null behind the camera */
  const project = (p) => {
    pv.copy(p).multiplyScalar(MM).project(camera);
    if (pv.z > 1) return null;
    return [(pv.x * 0.5 + 0.5) * size.w, (-pv.y * 0.5 + 0.5) * size.h];
  };
  // motion blur: draw n sub-frames and average them on a 2D canvas laid exactly over the WebGL one (the capture
  // screenshots the page, so the average is what gets recorded); with n = 1 the overlay is hidden
  let acc = null;
  const blur = (n, draw) => {
    if (n <= 1) {
      draw(0.5);
      if (acc) acc.style.display = 'none';
      return;
    }
    if (!acc) {
      acc = document.createElement('canvas');
      acc.style.pointerEvents = 'none';
      canvas.after(acc);
    }
    const r = canvas.getBoundingClientRect();
    Object.assign(acc.style, {display: 'block', position: 'fixed', left: `${r.left}px`, top: `${r.top}px`, width: `${r.width}px`, height: `${r.height}px`, zIndex: getComputedStyle(canvas).zIndex});
    if (acc.width !== canvas.width || acc.height !== canvas.height) {
      acc.width = canvas.width;
      acc.height = canvas.height;
    }
    const g = acc.getContext('2d');
    for (let k = 0; k < n; k++) {
      draw(k / (n - 1));
      g.globalAlpha = 1 / (k + 1); // a running mean: every sub-frame ends up with the same weight
      g.drawImage(canvas, 0, 0, acc.width, acc.height);
    }
    g.globalAlpha = 1;
  };
  // the studio's light level, 0 (dark) to 1 (the normal studio): for the intro, where the lights come up on the engine
  const lights = (k) => {
    sun.intensity = 2.3 * k;
    hemi.intensity = 0.7 * k;
    scene.environmentIntensity = k;
    scene.backgroundIntensity = Math.max(0.035, k);
    shade.material.opacity = 0.3 * k;
  };
  return {renderer, scene, camera, eng, resize, frame, project, size, blur, lights, sun};
}
