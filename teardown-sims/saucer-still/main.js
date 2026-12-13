// Halo SD-1 flying saucer: two look-development stills. t < 1: assembled, landed. t >= 1: exploded.
import {runSim} from '../kit/runtime.js';
import {createSaucerStage} from '../saucer-shared/stage.js';

const D2R = Math.PI / 180;
const SHOTS = [
  {cam: {tx: 0, ty: 0.42, tz: 0, az: 32, el: 17, d: 1.8, sx: 0, sy: -10}, ex: 0, tag: 'HOVERING · DRIVE ACTIVE', sub: 'HALO RING · 4 VECTORED NACELLES · GYRO CORE · GRAVITY DRIVE'},
  {cam: {tx: 0, ty: 0.48, tz: 0, az: 4, el: 21, d: 2.75, sx: 0, sy: 4}, ex: 1, tag: 'EXPLODED · ALL ASSEMBLIES', sub: 'TRUSS FRAME · PLANETARY GEARS · 3-AXIS GIMBAL · 4-STAGE DRIVE STACK'},
];

runSim({duration: 2, fps: 60, theme: 'light', hud: {enabled: false, title: 'halo', subtitle: ''}, director: {enabled: false}, watermark: ''}, async ({canvas, capture}) => {
  const st = createSaucerStage({canvas});
  const resize = () => st.resize(1600, 900, capture ? devicePixelRatio || 1 : Math.min(devicePixelRatio || 1, 2));
  resize();
  const ov = document.createElement('div');
  ov.style.cssText = 'position:absolute;left:0;top:0;width:1600px;height:900px;pointer-events:none;font-family:"JetBrains Mono",monospace;color:#1d1d1f';
  ov.innerHTML = `<div style="position:absolute;left:56px;top:48px;display:flex;gap:14px;align-items:center"><div style="background:#e8512a;color:#fff;font:700 13px/1 Inter,sans-serif;padding:10px 12px;letter-spacing:1px">SD-1</div><div><div style="font:800 26px/1 Inter,sans-serif;letter-spacing:-.5px">Halo SD-1 <span style="color:#e8512a">/</span></div><div style="font-size:10px;letter-spacing:2px;color:#8a857e;margin-top:6px">MECHANICAL SAUCER · LOOK DEVELOPMENT · REV B</div></div></div>
  <div style="position:absolute;left:56px;bottom:52px"><div style="font-size:10px;letter-spacing:2px;color:#8a857e">VIEW</div><div id="tag" style="font:800 30px/1.1 Inter,sans-serif;color:#e8512a;margin-top:6px"></div><div id="sub" style="font-size:10px;letter-spacing:1.6px;color:#8a857e;margin-top:8px"></div></div>
  <div style="position:absolute;right:56px;bottom:52px;font-size:10px;letter-spacing:2px;color:#8a857e;text-align:right">Ø 820 MM · 7.4 KG<br>REV B</div>`;
  document.getElementById('app').appendChild(ov);
  return {
    resize,
    render(t) {
      const s = SHOTS[t < 1 ? 0 : 1];
      st.frame({...s.cam, az: s.cam.az * D2R, el: s.cam.el * D2R}, s.ex);
      ov.querySelector('#tag').textContent = s.tag;
      ov.querySelector('#sub').textContent = s.sub;
      return {};
    },
  };
});
