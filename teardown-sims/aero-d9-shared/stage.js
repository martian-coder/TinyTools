// AERO-D9's stage: a #F6F4EF studio with a subtle technical floor grid, soft-box GI for the ceramic hull, a crisp
// contact shadow, GTAO kept off the floor. frame(cam, ch) poses the disc from kin.js's channels and draws one frame.
import * as THREE from 'three';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {GTAOPass} from 'three/addons/postprocessing/GTAOPass.js';
import {OutputPass} from 'three/addons/postprocessing/OutputPass.js';
import {Pass} from 'three/addons/postprocessing/Pass.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {buildDisc} from './model.js';

const V3 = THREE.Vector3;
export const COL = {bg: '#F6F4EF', floor: '#F6F4EF', dot: '#d9d5cc', ring: '#e7e3db', shadow: '#4a463f'};

const FLOOR_VERT = /* glsl */ `varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
const FLOOR_FRAG = /* glsl */ `uniform vec3 uF; uniform vec3 uD; uniform vec3 uR; uniform vec3 uBg; uniform float uOff; varying vec3 vW;
  float line(float x, float w){ float d = abs(fract(x) - 0.5) * 2.0; return 1.0 - smoothstep(1.0 - w * 2.0, 1.0, d); }
  void main(){
    vec2 p = vW.xz;
    float fw = fwidth(p.x * 4.0) + 1e-4;
    vec2 q = p / 0.25;
    float minor = max(1.0 - smoothstep(0.0, fwidth(q.x) * 1.2, abs(fract(q.x + 0.5) - 0.5)), 1.0 - smoothstep(0.0, fwidth(q.y) * 1.2, abs(fract(q.y + 0.5) - 0.5)));
    vec2 Q = p / 1.0;
    float major = max(1.0 - smoothstep(0.0, fwidth(Q.x) * 1.5, abs(fract(Q.x + 0.5) - 0.5)), 1.0 - smoothstep(0.0, fwidth(Q.y) * 1.5, abs(fract(Q.y + 0.5) - 0.5)));
    vec3 col = mix(uF, uD, minor * 0.32);
    col = mix(col, uD, major * 0.5);
    float fade = smoothstep(1.2, 5.5, length(vW.xz));
    gl_FragColor = vec4(mix(col, uBg, fade), 1.0);
  }`;

export function createDiscStage({canvas}) {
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
  gtao.blendIntensity = 1.0;
  gtao.updateGtaoMaterial({radius: 0.055, distanceExponent: 1.3, thickness: 0.6, scale: 1.25, samples: 16, distanceFallOff: 1.0, screenSpaceRadius: false});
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
    scene.environmentIntensity = 1.12;
    pm.dispose();
  }
  const sun = new THREE.DirectionalLight('#fffaf3', 2.2);
  sun.position.set(-0.35, 3.4, 0.55);
  sun.castShadow = true;
  Object.assign(sun.shadow.camera, {left: -0.8, right: 0.8, top: 0.8, bottom: -0.8, near: 0.5, far: 9});
  sun.shadow.mapSize.set(4096, 4096);
  sun.shadow.radius = 7;
  sun.shadow.blurSamples = 20;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.0015;
  scene.add(sun, sun.target);
  scene.add(new THREE.HemisphereLight('#fffdf8', '#cfc8bc', 0.62));
  // a soft contact shadow pooled under the hovering disc (painted, so it stays soft at any shadow-map size)
  const blobTex = (() => {
    const c = document.createElement('canvas');
    c.width = c.height = 128;
    const g = c.getContext('2d');
    const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    gr.addColorStop(0, 'rgba(40,34,28,0.55)');
    gr.addColorStop(0.45, 'rgba(40,34,28,0.32)');
    gr.addColorStop(1, 'rgba(40,34,28,0)');
    g.fillStyle = gr;
    g.fillRect(0, 0, 128, 128);
    return new THREE.CanvasTexture(c);
  })();
  const blob = new THREE.Mesh(new THREE.PlaneGeometry(1.0, 1.0).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({map: blobTex, transparent: true, depthWrite: false, toneMapped: false}));
  blob.position.y = 0.001;
  blob.renderOrder = 1;
  scene.add(blob);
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
    new THREE.ShadowMaterial({color: COL.shadow, opacity: 0.3, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8}),
  );
  shade.rotation.x = -Math.PI / 2;
  shade.receiveShadow = true;
  scene.add(shade);

  const bot = buildDisc();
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
  const frame = (cam, ch) => {
    bot.update(ch);
    // the contact pool fades and spreads as the stack rises for the exploded view
    const h = bot.root.position.y;
    blob.material.opacity = Math.max(0, Math.min(1, 1.25 - h * 1.1));
    blob.scale.setScalar(0.8 + h * 0.5);
    const {tx, ty, tz, az, el, d} = cam;
    camera.position.set(tx + d * Math.cos(el) * Math.sin(az), ty + d * Math.sin(el), tz + d * Math.cos(el) * Math.cos(az));
    camera.lookAt(tx, ty, tz);
    camera.setViewOffset(size.w, size.h, -(cam.sx ?? 0), -(cam.sy ?? 0), size.w, size.h);
    camera.updateMatrixWorld();
    composer.render();
  };
  const pv = new V3();
  /** a point in a layer's millimetres (or body mm when layer is null) to CSS px on the stage */
  const project = (p, layer = null) => {
    pv.set(p[0], p[1], p[2]);
    (layer ? bot.layers[layer] : bot.root.children[0]).localToWorld(pv);
    pv.project(camera);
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
