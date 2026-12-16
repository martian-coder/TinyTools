// The V12's geometry, all built from code against the reference photo (Honda RA121E front 3/4, Honda Collection
// Hall): satin-black block and cam covers, twelve aluminium trumpets in the valley, six polished primaries per bank
// sweeping down and back into a collector, a gear-driven front cover. Inside: lathed pistons, I-beam rods and a
// six-throw crank posed from kin.js. update(th, ex, cut) poses it: th crank angle, ex the explode 0..1, cut the
// section plane's z (shell parts are clipped in front of it; internals never are).
import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {BANK, CYL, DECK, E, piston, pinXY, psi, throwZ} from './kin.js';

const V3 = THREE.Vector3;
const LEN = 6 * E.pitch + 40; // block length, 640 mm (assumed)

const lathe = (pts, seg = 48) => new THREE.LatheGeometry(pts.map(([r, y]) => new THREE.Vector2(r, y)), seg);
const rbox = (w, h, d, r, seg = 3) => new RoundedBoxGeometry(w, h, d, seg, r);
const tube = (pts, r, seg = 64, rs = 20) => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, false, 'centripetal'), seg, r, rs, false);

/** a point in a bank's frame (x across, outboard positive; y up the bore; z along the crank) to engine space */
export const bankPt = (bank, x, y, z) => {
  const B = BANK[bank];
  return new V3(y * B.b[0] + x * B.p[0], y * B.b[1] + x * B.p[1], z);
};

export function buildEngine() {
  const root = new THREE.Group();
  const CLIP = new THREE.Plane(new V3(0, 0, -1), 1e4); // keeps z < constant; set by update()
  const clip = [CLIP];
  // every outside material clips at the section plane; the internals (int*) never do, so they stay whole in the cut
  const C = {clippingPlanes: clip, clipShadows: true};
  const M = {
    // the shell: satin magnesium black, a light clearcoat so the soft boxes draw long highlights on it
    shell: new THREE.MeshPhysicalMaterial({color: '#16171a', roughness: 0.42, metalness: 0.25, clearcoat: 0.55, clearcoatRoughness: 0.3, ...C}),
    shellMatte: new THREE.MeshPhysicalMaterial({color: '#1d1e22', roughness: 0.62, metalness: 0.2, clearcoat: 0.2, ...C}),
    black: new THREE.MeshPhysicalMaterial({color: '#141518', roughness: 0.35, metalness: 0.2, clearcoat: 0.6, clearcoatRoughness: 0.2, ...C}),
    rubber: new THREE.MeshStandardMaterial({color: '#0e0f11', roughness: 0.8, metalness: 0, ...C}),
    alu: new THREE.MeshStandardMaterial({color: '#dadde1', roughness: 0.22, metalness: 0.95, ...C}),
    aluSatin: new THREE.MeshStandardMaterial({color: '#bfc3c8', roughness: 0.45, metalness: 0.85, ...C}),
    pipe: new THREE.MeshStandardMaterial({color: '#eceae6', roughness: 0.12, metalness: 1, envMapIntensity: 1.15, ...C}), // polished inconel
    steel: new THREE.MeshStandardMaterial({color: '#c9ccd1', roughness: 0.25, metalness: 1, ...C}),
    bronze: new THREE.MeshStandardMaterial({color: '#9a7a52', roughness: 0.35, metalness: 0.9, ...C}),
    blue: new THREE.MeshStandardMaterial({color: '#2b5fae', roughness: 0.4, metalness: 0.6, ...C}),
    // the section face: raw cast metal, light, so the moving parts read against it
    cut: new THREE.MeshStandardMaterial({color: '#cfcac1', roughness: 0.7, metalness: 0, side: THREE.BackSide, ...C}),
    liner: new THREE.MeshStandardMaterial({color: '#8d9197', roughness: 0.35, metalness: 0.6, emissive: '#26272a', side: THREE.BackSide, ...C}),
    intAlu: new THREE.MeshStandardMaterial({color: '#e0e2e5', roughness: 0.25, metalness: 0.9}),
    intCrown: new THREE.MeshStandardMaterial({color: '#d4d7db', roughness: 0.32, metalness: 0.8, emissive: '#2c2d2f'}),
    intSatin: new THREE.MeshStandardMaterial({color: '#b8bcc2', roughness: 0.4, metalness: 0.85}),
    intSteel: new THREE.MeshStandardMaterial({color: '#c4c8cd', roughness: 0.22, metalness: 1}),
    // colour accents, the palette of the teardown kit's V8: a racing red, bronze bearings, gold, blue
    red: new THREE.MeshPhysicalMaterial({color: '#c8102e', roughness: 0.3, metalness: 0.1, clearcoat: 0.9, clearcoatRoughness: 0.12, ...C}),
    gold: new THREE.MeshStandardMaterial({color: '#e0b04f', roughness: 0.2, metalness: 1, ...C}), // gold-anodised trumpets
    yellow: new THREE.MeshPhysicalMaterial({color: '#f2b632', roughness: 0.35, metalness: 0, clearcoat: 0.5, ...C}),
    hose: new THREE.MeshPhysicalMaterial({color: '#2364c4', roughness: 0.5, metalness: 0, clearcoat: 0.3, ...C}), // blue silicone
    pipeTint: new THREE.MeshStandardMaterial({color: '#ffffff', vertexColors: true, roughness: 0.14, metalness: 1, envMapIntensity: 1.15, ...C}),
    intBronze: new THREE.MeshStandardMaterial({color: '#c08a4a', roughness: 0.3, metalness: 1}),
    intDark: new THREE.MeshPhysicalMaterial({color: '#202227', roughness: 0.38, metalness: 0.5, clearcoat: 0.5}),
    intSkirt: new THREE.MeshStandardMaterial({color: '#3a3d43', roughness: 0.55, metalness: 0.4}), // moly-coated skirt
    intTitan: new THREE.MeshStandardMaterial({color: '#a7b0bb', roughness: 0.3, metalness: 1}), // titanium rods
  };
  // heat tint along a primary: straw and bronze at the port, blue and violet, then bright inconel downstream
  const HEAT = [[0, '#d9b36a'], [0.12, '#b9814e'], [0.24, '#7d5c86'], [0.36, '#47669f'], [0.55, '#9aa6b5'], [0.75, '#eceae6'], [1, '#eceae6']].map(([u, c]) => [u, new THREE.Color(c)]);
  const heatTint = (geo, tubular, radial) => {
    const n = geo.attributes.position.count;
    const col = new Float32Array(n * 3);
    const c = new THREE.Color();
    for (let v = 0; v < n; v++) {
      const u = Math.floor(v / (radial + 1)) / tubular;
      let k = 0;
      while (k < HEAT.length - 2 && u > HEAT[k + 1][0]) k++;
      const [u0, c0] = HEAT[k];
      const [u1, c1] = HEAT[k + 1];
      c.copy(c0).lerp(c1, Math.min(1, Math.max(0, (u - u0) / (u1 - u0))));
      col.set([c.r, c.g, c.b], v * 3);
    }
    geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
    return geo;
  };
  const add = (parent, geo, mat, cast = true) => {
    const m = new THREE.Mesh(geo, mat);
    m.castShadow = cast;
    m.receiveShadow = true;
    parent.add(m);
    return m;
  };
  // a shell mesh also gets a red back-face twin: where the plane cuts it open, the inside reads as a red section face
  const shell = (parent, geo, mat = M.shell) => {
    const m = add(parent, geo, mat);
    const c = new THREE.Mesh(geo, M.cut);
    c.renderOrder = -1;
    m.add(c);
    return m;
  };
  const parts = {}; // groups that move in the explode

  // ------------------------------------------------------------ crankcase and sump
  const lower = new THREE.Group();
  root.add(lower);
  parts.lower = lower;
  shell(lower, rbox(250, 110, LEN, 14).translate(0, -20, 0));
  // (no solid skirts up to the banks: they would fill the bores, which are hollow now and show their pistons)
  // external ribs on the crankcase sides, one per bulkhead
  for (let k = 0; k <= 6; k++) {
    const z = (3 - k) * E.pitch;
    for (const s of [1, -1]) add(lower, rbox(10, 90, 14, 3), M.shell).position.set(s * 128, -10, z);
  }
  // the sump: shallow, finned underneath, scavenge pump stack on the left side (the round black bodies in the photo)
  const sump = new THREE.Group();
  root.add(sump);
  parts.sump = sump;
  shell(sump, rbox(230, 40, LEN - 30, 10).translate(0, -92, 0), M.shellMatte);
  for (let i = 0; i < 13; i++) add(sump, new THREE.BoxGeometry(200, 10, 4), M.shellMatte).position.set(0, -117, -290 + i * 48);
  const pumps = new THREE.Group();
  sump.add(pumps);
  for (let i = 0; i < 4; i++) {
    const p = add(pumps, lathe([[0, -22], [30, -22], [33, -18], [33, 18], [30, 22], [0, 22]], 40), M.black);
    p.rotation.x = Math.PI / 2;
    p.position.set(148, -70, 150 - i * 62);
    const cap = add(pumps, new THREE.CylinderGeometry(14, 14, 50, 24), M.aluSatin);
    cap.rotation.x = Math.PI / 2;
    cap.position.set(148, -70, 150 - i * 62);
  }
  const drive = add(pumps, new THREE.CylinderGeometry(10, 10, 280, 20), M.aluSatin);
  drive.rotation.x = Math.PI / 2;
  drive.position.set(148, -70, 56);

  // ------------------------------------------------------------ crankshaft: mains, webs with counterweights, pins
  const crank = new THREE.Group();
  root.add(crank);
  for (let k = 0; k <= 6; k++) {
    const j = add(crank, new THREE.CylinderGeometry(26, 26, 22, 40), M.intSteel);
    j.rotation.x = Math.PI / 2;
    j.position.z = (3 - k) * E.pitch;
  }
  const web = (() => {
    const sh = new THREE.Shape();
    sh.absarc(0, 0, 58, Math.PI * 0.12, Math.PI * 0.88, true); // counterweight side (down)
    sh.absarc(0, E.r, 30, Math.PI * 0.95, Math.PI * 0.05, true); // round the pin end (up)
    const g = new THREE.ExtrudeGeometry(sh, {depth: 14, bevelEnabled: true, bevelThickness: 2, bevelSize: 2, bevelSegments: 2, curveSegments: 24});
    g.translate(0, 0, -7);
    return g;
  })();
  const throws = [];
  for (let k = 0; k < 6; k++) {
    const t = new THREE.Group();
    t.position.z = throwZ(k);
    crank.add(t);
    for (const dz of [-38, 38]) add(t, web, M.intDark).position.z = dz;
    const pin = add(t, new THREE.CylinderGeometry(22, 22, 62, 36), M.intSteel);
    pin.rotation.x = Math.PI / 2;
    pin.position.y = E.r;
    throws.push(t);
  }
  // front: damper and the timing gear on the nose
  const nose = add(crank, new THREE.CylinderGeometry(16, 16, 90, 24), M.intSteel);
  nose.rotation.x = Math.PI / 2;
  nose.position.z = 3 * E.pitch + 50;

  // ------------------------------------------------------------ pistons and rods
  const pistonGeo = lathe([[0, 22], [E.bore / 2 - 2, 22], [E.bore / 2, 20], [E.bore / 2, 12], [E.bore / 2 - 0.6, 11], [E.bore / 2 - 0.6, 9.5], [E.bore / 2, 9], [E.bore / 2, 4], [E.bore / 2 - 4, -8], [E.bore / 2 - 6, -8], [E.bore / 2 - 6, 18], [0, 18]], 56);
  const crownGeo = new THREE.CylinderGeometry(E.bore / 2 - 2.5, E.bore / 2 - 2.5, 0.8, 48);
  const rodGeo = (() => {
    // an I-beam rod, big end at the origin, small end at +rod
    const sh = new THREE.Shape();
    sh.absarc(0, 0, 32, -Math.PI * 0.15, Math.PI * 1.15, true);
    sh.lineTo(-9, E.rod - 14);
    sh.absarc(0, E.rod, 15, Math.PI * 1.2, -Math.PI * 0.2, true);
    sh.lineTo(9, 26);
    const hole1 = new THREE.Path();
    hole1.absarc(0, 0, 22.5, 0, Math.PI * 2, false);
    const hole2 = new THREE.Path();
    hole2.absarc(0, E.rod, 9, 0, Math.PI * 2, false);
    sh.holes.push(hole1, hole2);
    const g = new THREE.ExtrudeGeometry(sh, {depth: 16, bevelEnabled: true, bevelThickness: 1.5, bevelSize: 1.5, bevelSegments: 2, curveSegments: 28});
    g.translate(0, 0, -8);
    return g;
  })();
  const glowMat = CYL.map(() => new THREE.MeshBasicMaterial({color: '#ff5a1f', transparent: true, opacity: 0, depthWrite: false, toneMapped: false}));
  // the charge in the cylinder, coloured by stroke as in the kit's V8: blue air and fuel, the flash, grey exhaust
  const PH = {air: new THREE.Color('#4a90e2'), squeeze: new THREE.Color('#2b5fae'), hot: new THREE.Color('#ffd27a'), fire: new THREE.Color('#ff5a1f'), burnt: new THREE.Color('#8b8f95')};
  const charge = (p, col) => {
    if (p < 25) return col.copy(PH.hot).lerp(PH.fire, p / 25), 0.92;
    if (p < 180) return col.copy(PH.fire).lerp(PH.burnt, (p - 25) / 155), 0.92 - 0.62 * ((p - 25) / 155);
    if (p < 360) return col.copy(PH.burnt), 0.34 - 0.2 * ((p - 180) / 180);
    if (p < 540) return col.copy(PH.air), 0.3 + 0.32 * ((p - 360) / 180);
    return col.copy(PH.air).lerp(PH.squeeze, (p - 540) / 180), 0.62 + 0.18 * ((p - 540) / 180);
  };
  const cyl = CYL.map((cy, i) => {
    const B = BANK[cy.bank];
    const g = new THREE.Group(); // bank frame at this cylinder
    g.position.z = cy.z;
    g.rotation.z = B.rotZ;
    root.add(g);
    const pst = new THREE.Group();
    g.add(pst);
    add(pst, pistonGeo, M.intSkirt);
    add(pst, new THREE.CylinderGeometry(E.bore / 2 + 0.05, E.bore / 2 + 0.05, 8, 56, 1, true), M.intAlu).position.y = 16; // polished crown land
    for (const y of [10.2, 6.5]) add(pst, new THREE.CylinderGeometry(E.bore / 2 + 0.15, E.bore / 2 + 0.15, 1.2, 56, 1, true), M.intSteel).position.y = y; // rings
    add(pst, crownGeo, M.intCrown).position.y = 22.4;
    const glow = new THREE.Mesh(new THREE.CylinderGeometry(E.bore / 2 - 1, E.bore / 2 - 1, 1, 40, 1, false), glowMat[i]);
    glow.renderOrder = 2;
    glow.position.y = 30;
    pst.add(glow);
    const gp = add(pst, new THREE.CylinderGeometry(9, 9, E.bore - 10, 20), M.intSteel);
    gp.rotation.x = Math.PI / 2;
    const rod = add(root, rodGeo, M.intSteel);
    return {cy, g, pst, rod, glow, gain: 1};
  });

  // ------------------------------------------------------------ block banks, heads, cam covers (per bank)
  const banks = {};
  for (const bank of ['L', 'R']) {
    const B = BANK[bank];
    const s = B.out;
    const zc = bank === 'L' ? E.stagger / 2 : -E.stagger / 2;
    const frame = new THREE.Group();
    frame.rotation.z = B.rotZ;
    frame.position.z = zc;
    root.add(frame);
    // the bank block, built hollow so the pistons show in their bores once the head is off: a deck plate with twelve
    // holes, a liner down each bore (honed inside: the section colour), side and end walls round a water jacket
    const blk = new THREE.Group();
    frame.add(blk);
    const BW = 118; // block width across the bank
    const BL = LEN - 30;
    const T = 16; // deck and wall thickness
    const y0 = 70; // the block's foot, where it meets the crankcase skirts
    {
      const sh = new THREE.Shape();
      const hw = BW / 2 - 2;
      const hl = BL / 2 - 2;
      const r = 8;
      sh.moveTo(-hw + r, -hl);
      sh.lineTo(hw - r, -hl);
      sh.quadraticCurveTo(hw, -hl, hw, -hl + r);
      sh.lineTo(hw, hl - r);
      sh.quadraticCurveTo(hw, hl, hw - r, hl);
      sh.lineTo(-hw + r, hl);
      sh.quadraticCurveTo(-hw, hl, -hw, hl - r);
      sh.lineTo(-hw, -hl + r);
      sh.quadraticCurveTo(-hw, -hl, -hw + r, -hl);
      for (let k = 0; k < 6; k++) {
        const h = new THREE.Path();
        h.absarc(0, -throwZ(k), E.bore / 2 + 0.5, 0, Math.PI * 2, true);
        sh.holes.push(h);
      }
      const g = new THREE.ExtrudeGeometry(sh, {depth: T - 4, bevelEnabled: true, bevelThickness: 2, bevelSize: 2, bevelSegments: 2, curveSegments: 40});
      g.rotateX(-Math.PI / 2); // shape (x, -z) extruded up y
      g.translate(0, DECK - T + 2, 0);
      shell(blk, g).castShadow = false; // no shadow down the bores: the crowns must read from above
    }
    const wallH = DECK - T - y0 + 1;
    const wallY = y0 + wallH / 2;
    for (const x of [-(BW / 2 - T / 2), BW / 2 - T / 2]) shell(blk, rbox(T, wallH, BL, 5).translate(x, wallY, 0)).castShadow = false;
    for (const z of [-(BL / 2 - T / 2), BL / 2 - T / 2]) shell(blk, rbox(BW, wallH, T, 5).translate(0, wallY, z)).castShadow = false;
    for (let k = 0; k < 6; k++) {
      const geo = new THREE.CylinderGeometry(E.bore / 2 + 0.5, E.bore / 2 + 0.5, wallH + 2, 56, 1, true).translate(0, wallY, throwZ(k));
      add(blk, geo, M.shell, false);
      add(blk, geo, M.liner, false); // the honed bore, lit a little from within so a piston deep in it still reads
    }
    // the water rail along the outboard flank and the bosses of the head studs
    add(blk, rbox(16, 26, LEN - 80, 6).translate(s * 63, DECK - 50, 0), M.shell);
    // a steel ring round every bore on the deck: they show when the head lifts off
    for (let k = 0; k < 6; k++) {
      const ring = add(blk, new THREE.TorusGeometry(E.bore / 2 + 2, 2.4, 10, 48), M.steel);
      ring.rotation.x = Math.PI / 2;
      ring.position.set(0, DECK + 0.5, throwZ(k));
    }
    for (let k = 0; k < 7; k++) for (const x of [-56, 56]) add(blk, new THREE.CylinderGeometry(6, 6, 24, 16), M.shell).position.set(x, DECK - 10, (3 - k) * E.pitch);

    // the head: a deep casting with port faces on both sides
    const head = new THREE.Group();
    frame.add(head);
    shell(head, rbox(150, 62, LEN - 20, 12).translate(0, DECK + 31, 0));
    // exhaust port flanges outboard, one per cylinder
    for (let k = 0; k < 6; k++) {
      const f = add(head, rbox(14, 50, 64, 4), M.shell);
      f.position.set(s * 78, DECK + 26, throwZ(k));
    }
    // the cam cover: two cam towers joined, a raised spine, a row of plug wells, bolts along both edges
    const cover = new THREE.Group();
    frame.add(cover);
    shell(cover, rbox(140, 46, LEN - 34, 18).translate(0, DECK + 85, 0));
    add(cover, rbox(52, 14, LEN - 90, 6).translate(0, DECK + 112, 0), M.shell);
    for (const x of [-46, 46]) add(cover, rbox(30, 10, LEN - 70, 5).translate(x, DECK + 108, 0), M.red);
    for (let k = 0; k < 6; k++) {
      // the coil-on-plug: a black boot with a steel collar standing in the well
      const z = throwZ(k);
      add(cover, new THREE.CylinderGeometry(15, 15, 6, 28), M.steel).position.set(0, DECK + 120, z);
      add(cover, new THREE.CylinderGeometry(11, 13, 26, 24), M.rubber).position.set(0, DECK + 134, z);
      const lead = add(cover, tube([new V3(0, DECK + 146, z), new V3(-s * 10, DECK + 154, z - 20), new V3(-s * 22, DECK + 150, z - 45)], 3, 16, 8), M.rubber);
      void lead;
    }
    for (let i = 0; i < 15; i++) {
      const z = -LEN / 2 + 40 + i * ((LEN - 80) / 14);
      for (const x of [-64, 64]) add(cover, new THREE.CylinderGeometry(4.5, 4.5, 5, 6), M.steel).position.set(x, DECK + 108.5, z);
    }
    // cam drive gears showing at the front of each head
    for (const x of [-34, 34]) {
      const gear = add(head, new THREE.CylinderGeometry(34, 34, 14, 48), M.steel);
      gear.rotation.x = Math.PI / 2;
      gear.position.set(x, DECK + 70, LEN / 2 - 4);
    }

    // intake: the inboard runners rise into the valley, each topped by an aluminium trumpet and an injector
    const intake = new THREE.Group();
    root.add(intake);
    const trumpet = lathe([[22, 0], [22, 55], [24, 70], [28, 82], [34, 90], [38, 93], [39, 96], [36.5, 97], [33, 92], [27, 84], [23.5, 72], [20.5, 55], [20.5, 0]], 64);
    for (let k = 0; k < 6; k++) {
      const z = throwZ(k) + zc;
      // the runner base: a black rounded block on the inboard face of the head, angled up into the valley
      const base = bankPt(bank, -70, DECK + 30, z);
      const top = new V3(s * 52, DECK + 175, z);
      const run = add(intake, tube([base, base.clone().lerp(top, 0.55).add(new V3(-s * 8, 0, 0)), top], 23, 24, 28), M.shell);
      void run;
      const tr = add(intake, trumpet, M.alu);
      tr.position.copy(top);
      // the injector: a steel body with a black connector, leaning in from the outboard side
      const inj = new THREE.Group();
      intake.add(inj);
      inj.position.copy(top).add(new V3(s * 30, -36, 0));
      inj.rotation.z = s * 0.7;
      add(inj, new THREE.CylinderGeometry(6, 6, 34, 16), M.steel);
      add(inj, rbox(14, 12, 16, 3).translate(0, 22, 0), M.black);
    }
    // fuel rail along each row of injectors, with the blue anodised fittings the photo shows at each end
    const railPts = [new V3(s * 96, DECK + 158, LEN / 2 - 20), new V3(s * 96, DECK + 158, -LEN / 2 + 20)];
    add(intake, tube(railPts, 7, 8, 16), M.red);
    for (const p of railPts) {
      const f = add(intake, new THREE.CylinderGeometry(10, 10, 16, 6), M.black);
      f.position.copy(p);
      f.rotation.x = Math.PI / 2;
    }

    // exhaust: six primaries leave the outboard ports, drop down the flank and gather into a collector at the rear
    const exhaust = new THREE.Group();
    root.add(exhaust);
    const R = 19; // primary radius, ~38 mm OD (assumed)
    const coll = {start: new V3(s * 222, -58, -LEN / 2 + 30), end: new V3(s * 200, -86, -LEN / 2 - 230)};
    for (let k = 0; k < 6; k++) {
      const z = throwZ(k) + zc;
      const p0 = bankPt(bank, 82, DECK + 26, z);
      const p1 = bankPt(bank, 130, DECK + 6, z);
      const p2 = bankPt(bank, 170, DECK - 70, z - 10);
      // fan the six into a tight 2-by-3 bundle as they turn rearward
      const row = k % 2;
      const col = Math.floor(k / 2);
      const bx = s * (206 + row * 38);
      const by = -10 - col * 34;
      const p3 = new V3(bx, by + 40, z - 60 - k * 18);
      const p4 = new V3(bx, by, -LEN / 2 + 140);
      const p5 = coll.start.clone().add(new V3(s * (row - 0.5) * 30, (1 - col) * 22, 0));
      add(exhaust, tube([p0, p1, p2, p3, p4, p5], R, 96, 22), M.pipe);
      const flange = add(exhaust, rbox(8, 48, 48, 3), M.steel);
      flange.position.copy(bankPt(bank, 86, DECK + 26, z));
      flange.rotation.z = B.rotZ;
    }
    // the collector: a taper from the bundle to the tail pipe, then the slip joint
    const cl = lathe([[0, 0], [52, 0], [52, 40], [44, 120], [34, 210], [34, 240], [36, 242], [36, 256], [0, 256]], 48);
    const c = add(exhaust, cl, M.pipe);
    c.position.copy(coll.start);
    c.lookAt(coll.end);
    c.rotateX(Math.PI / 2);
    banks[bank] = {frame, blk, head, cover, intake, exhaust};
  }

  // ------------------------------------------------------------ front: timing cover, water pumps, alternator
  const front = new THREE.Group();
  root.add(front);
  {
    const sh = new THREE.Shape();
    sh.moveTo(-120, -60);
    sh.lineTo(120, -60);
    sh.lineTo(150, 40);
    sh.lineTo(150, 230);
    sh.lineTo(70, 260);
    sh.lineTo(0, 140);
    sh.lineTo(-70, 260);
    sh.lineTo(-150, 230);
    sh.lineTo(-150, 40);
    sh.closePath();
    const g = new THREE.ExtrudeGeometry(sh, {depth: 24, bevelEnabled: true, bevelThickness: 5, bevelSize: 5, bevelSegments: 3, curveSegments: 6});
    g.translate(0, 0, LEN / 2 - 6);
    shell(front, g, M.shellMatte);
    // ribs and bosses cast into the cover
    for (const [x, y] of [[-95, 40], [95, 40], [-110, 170], [110, 170], [0, 20]]) {
      const b = add(front, new THREE.CylinderGeometry(22, 22, 12, 32), M.shell);
      b.rotation.x = Math.PI / 2;
      b.position.set(x, y, LEN / 2 + 28);
      const bolt = add(front, new THREE.CylinderGeometry(7, 7, 6, 6), M.steel);
      bolt.rotation.x = Math.PI / 2;
      bolt.position.set(x, y, LEN / 2 + 36);
    }
    // the two water pumps low on the cover, with their outlet hoses curling up to the heads
    for (const s of [1, -1]) {
      const wp = add(front, lathe([[0, 0], [40, 0], [42, 4], [42, 30], [30, 44], [0, 44]], 40), M.shell);
      wp.rotation.x = Math.PI / 2;
      wp.position.set(s * 112, -20, LEN / 2 + 30);
      add(front, tube([new V3(s * 150, -10, LEN / 2 + 50), new V3(s * 178, 40, LEN / 2 + 40), new V3(s * 170, 140, LEN / 2 + 10), new V3(s * 150, 210, LEN / 2 - 30)], 9, 32, 16), M.rubber);
    }
    const alt = add(front, lathe([[0, 0], [36, 0], [38, 6], [38, 70], [30, 80], [0, 80]], 40), M.aluSatin);
    alt.rotation.x = Math.PI / 2;
    alt.scale.setScalar(0.7);
    alt.position.set(-132, -60, LEN / 2 - 30);
  }
  parts.front = front;

  // the whole engine on its stand plate (the photo's mounting plate under the sump)
  const plate = add(root, rbox(360, 10, 420, 4).translate(0, -136, 0), M.black);
  plate.visible = false;

  // ------------------------------------------------------------ pose
  const home = new Map();
  const remember = (o) => home.set(o, o.position.clone());
  for (const b of Object.values(banks)) for (const o of [b.blk, b.head, b.cover, b.intake, b.exhaust]) remember(o);
  for (const o of [parts.sump, parts.front]) remember(o);
  const tmp = new V3();

  const update = (th, ex = 0, cutZ = 1e4) => {
    CLIP.constant = cutZ;
    crank.rotation.z = (-th * Math.PI) / 180; // clockwise seen from the front (+z)
    CYL.forEach((cy, i) => {
      const c = cyl[i];
      const {s, P} = piston(i, th);
      c.pst.position.y = s; // the piston's origin is its pin
      // the rod from the crank pin to the piston pin, in engine space
      const B = BANK[cy.bank];
      const pin = new V3(s * B.b[0], s * B.b[1], cy.z);
      const big = new V3(P[0], P[1], cy.z);
      c.rod.position.copy(big);
      c.rod.rotation.set(0, 0, Math.atan2(pin.y - big.y, pin.x - big.x) - Math.PI / 2);
      // the charge column fills the chamber: from the crown (22 mm above the pin) to the deck, plus 10 mm of head
      const h = Math.max(0, DECK - s - 22) + 10;
      c.glow.scale.y = h * c.glow.scale.x; // a scene collapses the glow with setScalar(~0); keep it collapsed
      c.glow.position.y = 22 + h / 2;
      glowMat[i].opacity = charge(psi(i, th), glowMat[i].color) * c.gain; // gain: a scene fading a cylinder out
      c.glow.visible = cutZ < 5e3; // only in the section: with the heads off it would poke out of the bores
    });
    // explode: every assembly moves out along its own axis
    // ex: one number for everything, or a per-assembly object {head, cover, intake, exhaust, sump, front}
    const X = typeof ex === 'number' ? {head: ex, cover: ex, intake: ex, exhaust: ex, sump: ex, front: ex} : {head: 0, cover: 0, intake: 0, exhaust: 0, sump: 0, front: 0, ...ex};
    for (const [bank, b] of Object.entries(banks)) {
      const B = BANK[bank];
      const along = (o, d) => o.position.copy(home.get(o)).add(tmp.set(0, d, 0));
      along(b.blk, 0);
      along(b.head, 70 * X.head);
      along(b.cover, 170 * X.cover);
      b.intake.position.copy(home.get(b.intake)).add(tmp.set(B.b[0] * 260 * X.intake - B.out * 100 * X.intake, B.b[1] * 260 * X.intake, 0));
      b.exhaust.position.copy(home.get(b.exhaust)).add(tmp.set(B.out * 160 * X.exhaust, -40 * X.exhaust, -30 * X.exhaust));
    }
    parts.sump.position.copy(home.get(parts.sump)).add(tmp.set(0, -110 * X.sump, 0));
    parts.front.position.copy(home.get(parts.front)).add(tmp.set(0, 0, 200 * X.front));
  };
  update(0, 0);
  return {root, update, CLIP, cyl, banks, parts, crank, LEN};
}
void pinXY;
void mergeGeometries;
