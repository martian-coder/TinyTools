// The SD-1's stage (adapted from the SC-8's): a warm off-white studio, a floor of faint survey dots and rings that slides under the robot as it
// walks, a soft shadow, GTAO kept off the floor, four soft boxes for the white shell to catch. frame(pose, ch, cam,
// opts) poses the robot and draws one frame.
import * as THREE from 'three';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {GTAOPass} from 'three/addons/postprocessing/GTAOPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {Pass} from 'three/addons/postprocessing/Pass.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {buildSaucer} from './model.js';

const V3 = THREE.Vector3;
export const COL = {bg: '#f8f5f0', floor: '#f6f2ec', dot: '#ddd5ca', ring: '#e9dcd2', shadow: '#5b4f44'};

const FLOOR_VERT = /* glsl */ `varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
const FLOOR_FRAG = /* glsl */ `uniform vec3 uF; uniform vec3 uD; uniform vec3 uR; uniform vec3 uBg; uniform float uOff; varying vec3 vW;
  void main(){
    // survey dots every 8 cm, sliding toward -z as the robot walks forward
    vec2 p = vec2(vW.x, vW.z + uOff);
    vec2 g = abs(fract(p / 0.08) - 0.5) * 0.08;
    float dotm = 1.0 - smoothstep(0.0022, 0.0034, length(g));
    // two survey rings round the robot, fixed to it
    float r = length(vW.xz);
    float ring = (1.0 - smoothstep(0.0, 0.0024, abs(r - 0.78))) + 0.6 * (1.0 - smoothstep(0.0, 0.0018, abs(r - 1.15)));
    vec3 col = mix(uF, uD, dotm * 0.18);
    col = mix(col, uR, clamp(ring, 0.0, 1.0) * 0.25);
    float fade = smoothstep(0.9, 3.2, length(vW.xz));
    gl_FragColor = vec4(mix(col, uBg, fade), 1.0);
  }`;

export function createSaucerStage({canvas}) {
  const renderer = new THREE.WebGLRenderer({canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'});
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.VSMShadowMap;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(COL.bg);
  const camera = new THREE.PerspectiveCamera(28, 16 / 9, 0.02, 40);
  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, {type: THREE.HalfFloatType, samples: 8}));
  composer.addPass(new RenderPass(scene, camera));
  const gtao = new GTAOPass(scene, camera, 4, 4);
  gtao.output = GTAOPass.OUTPUT.Default;
  gtao.blendIntensity = 0.8;
  gtao.updateGtaoMaterial({radius: 0.04, distanceExponent: 1.4, thickness: 0.5, scale: 1.0, samples: 16, distanceFallOff: 1.0, screenSpaceRadius: false});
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
  const floorVis = (v) => () => {
    floor.visible = v;
    shade.visible = v;
  };
  composer.addPass(new Toggle(floorVis(false)));
  composer.addPass(gtao);
  composer.addPass(new Toggle(floorVis(true)));
  composer.addPass(new OutputPass());

  {
    const env = new THREE.Scene();
    env.background = new THREE.Color('#dedad3');
    const box = (w, h, pos, k) => {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({color: new THREE.Color(1, 0.99, 0.97).multiplyScalar(k), side: THREE.DoubleSide}));
      m.position.copy(pos);
      m.lookAt(0, 0, 0);
      env.add(m);
    };
    box(12, 12, new V3(0, 14, 2), 2.4);
    box(3, 14, new V3(-12, 4, 6), 2.8);
    box(3, 14, new V3(12, 4, -4), 1.9);
    box(18, 2, new V3(0, 2, 14), 1.4);
    const g = new THREE.Mesh(new THREE.CircleGeometry(40, 32), new THREE.MeshBasicMaterial({color: '#c8c1b6', side: THREE.DoubleSide}));
    g.rotation.x = -Math.PI / 2;
    g.position.y = -2;
    env.add(g);
    const pm = new THREE.PMREMGenerator(renderer);
    scene.environment = pm.fromScene(env, 0.02).texture;
    scene.environmentIntensity = 1.0;
    pm.dispose();
  }
  const sun = new THREE.DirectionalLight('#fffaf3', 2.2);
  sun.position.set(-1.0, 3.0, 1.4);
  sun.castShadow = true;
  Object.assign(sun.shadow.camera, {left: -1.1, right: 1.1, top: 1.1, bottom: -1.1, near: 0.5, far: 9});
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.radius = 22;
  sun.shadow.blurSamples = 20;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.0015;
  scene.add(sun, sun.target);
  scene.add(new THREE.HemisphereLight('#fffdf8', '#d6cfc4', 0.75));
  // the gravity drive's glow, thrown down onto the floor
  const drive = new THREE.SpotLight('#ff6a32', 2.2, 1.2, 0.75, 1, 1.2);
  drive.position.set(0, 0.36, 0);
  drive.target.position.set(0, 0, 0);
  scene.add(drive, drive.target);
  // and a soft orange pool on the floor under it (the floor shader is unlit, so the glow is painted on)
  const pool = new THREE.Mesh(
    new THREE.PlaneGeometry(1.4, 1.4),
    new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      toneMapped: false,
      uniforms: {uC: {value: new THREE.Color('#ff7a45')}},
      vertexShader: 'varying vec2 vU; void main(){ vU = uv - 0.5; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'uniform vec3 uC; varying vec2 vU; void main(){ float r = length(vU) * 2.0; float a = 0.55 * exp(-r * r * 7.0) + 0.12 * exp(-r * r * 2.0); gl_FragColor = vec4(uC, a); }',
    }),
  );
  pool.rotation.x = -Math.PI / 2;
  pool.position.y = 0.0015;
  pool.renderOrder = 2;
  scene.add(pool);

  const floorMat = new THREE.ShaderMaterial({
    vertexShader: FLOOR_VERT,
    fragmentShader: FLOOR_FRAG,
    uniforms: {uF: {value: new THREE.Color(COL.floor)}, uD: {value: new THREE.Color(COL.dot)}, uR: {value: new THREE.Color(COL.ring)}, uBg: {value: new THREE.Color(COL.bg)}, uOff: {value: 0}},
    toneMapped: false,
  });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), floorMat);
  floor.rotation.x = -Math.PI / 2;
  scene.add(floor);
  const shade = new THREE.Mesh(
    new THREE.PlaneGeometry(40, 40),
    new THREE.ShadowMaterial({color: COL.shadow, opacity: 0.14, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8}),
  );
  shade.rotation.x = -Math.PI / 2;
  shade.receiveShadow = true;
  scene.add(shade);

  const bot = buildSaucer();
  scene.add(bot.root);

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
  // cam: target (tx, ty, tz) in metres, azimuth from +z toward +x, elevation (radians), distance, sx/sy screen shift
  const frame = (cam, ex = 0) => {
    bot.update(ex);
    const {tx, ty, tz, az, el, d} = cam;
    camera.position.set(tx + d * Math.cos(el) * Math.sin(az), ty + d * Math.sin(el), tz + d * Math.cos(el) * Math.cos(az));
    camera.lookAt(tx, ty, tz);
    camera.setViewOffset(size.w, size.h, -(cam.sx ?? 0), -(cam.sy ?? 0), size.w, size.h);
    camera.updateMatrixWorld();
    composer.render();
  };
  const pv = new V3();
  /** a point in body millimetres to CSS px on the 1600 x 900 stage */
  const project = (p) => {
    pv.set(p[0] * 0.001, p[1] * 0.001, p[2] * 0.001).project(camera);
    if (pv.z > 1) return null;
    return [(pv.x * 0.5 + 0.5) * size.w, (-pv.y * 0.5 + 0.5) * size.h];
  };
  const setQuality = ({samples, ao, shadow}) => {
    if (samples !== undefined)
      for (const t of [composer.renderTarget1, composer.renderTarget2]) {
        t.samples = samples;
        t.dispose();
      }
    if (ao !== undefined) gtao.enabled = ao;
    if (shadow !== undefined) {
      sun.shadow.mapSize.set(shadow, shadow);
      sun.shadow.map?.dispose();
      sun.shadow.map = null;
    }
  };
  return {renderer, scene, camera, bot, composer, gtao, sun, resize, frame, project, size, setQuality};
}
