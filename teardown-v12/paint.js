// Repaint the BYTEFLARE car's body colour, keeping the carbon parts black and the red livery red: the glossy body
// panels (the car's paint material and the engine cover's black) take the new paint, and the cover's livery canvas
// has its black ground repainted so the stripes and lettering sit on the new colour.
import * as THREE from 'three';

const BODY = new Set(['111316', '121316']);

export function paintCar(root, {color, metalness = 0.5, roughness = 0.28, clearcoat = 1, flake = 0}) {
  const target = new THREE.Color(color);
  const done = new Set();
  root.traverse((o) => {
    if (!o.isMesh || !o.material || done.has(o.material)) return;
    const m = o.material;
    done.add(m);
    if (m.map && m.map.image && m.map.image.getContext) {
      // the livery canvas: swap its near-black ground for the paint colour (sRGB bytes)
      const cv = m.map.image;
      const g = cv.getContext('2d');
      const img = g.getImageData(0, 0, cv.width, cv.height);
      const d = img.data;
      const [r, gg, b] = [target.r, target.g, target.b].map((v) => Math.round(new THREE.Color().setRGB(v, 0, 0).convertLinearToSRGB().r * 255));
      for (let i = 0; i < d.length; i += 4) {
        if (d[i] < 40 && d[i + 1] < 40 && d[i + 2] < 44) {
          d[i] = r;
          d[i + 1] = gg;
          d[i + 2] = b;
        }
      }
      g.putImageData(img, 0, 0);
      m.map.needsUpdate = true;
      Object.assign(m, {metalness, roughness});
      if ('clearcoat' in m) m.clearcoat = clearcoat;
      return;
    }
    if (m.color && BODY.has(m.color.getHexString())) {
      m.color.copy(target);
      Object.assign(m, {metalness, roughness});
      if ('clearcoat' in m) m.clearcoat = clearcoat;
      if (flake && 'sheen' in m) {
        m.sheen = flake;
        m.sheenColor = new THREE.Color('#ffffff');
      }
    }
  });
}
