// Fade whole assemblies in and out: every mesh under the given roots gets its own copy of its material (shared by all
// meshes that shared the original), transparent only while it is actually see-through, hidden when gone. The copies
// keep the original clipping-plane array, so the section plane still moves them.
export function makeFader(roots, skip = () => false) {
  const copies = new Map();
  const meshes = [];
  for (const r of roots)
    r.traverse((o) => {
      if (!o.material || skip(o)) return;
      if (!copies.has(o.material)) {
        const m = o.material.clone();
        m.clippingPlanes = o.material.clippingPlanes;
        m.userData.base = {opacity: m.opacity, transparent: m.transparent, depthWrite: m.depthWrite};
        copies.set(o.material, m);
      }
      o.material = copies.get(o.material);
      meshes.push(o);
    });
  const mats = [...copies.values()];
  let last = -1;
  return (a) => {
    if (a === last) return;
    last = a;
    for (const m of mats) {
      const b = m.userData.base;
      const tr = b.transparent || a < 0.999;
      if (m.transparent !== tr) {
        m.transparent = tr;
        m.depthWrite = tr ? b.depthWrite && a >= 0.999 : b.depthWrite;
        m.needsUpdate = true;
      }
      m.opacity = b.opacity * a;
    }
    for (const o of meshes) o.visible = a > 0.01;
  };
}
