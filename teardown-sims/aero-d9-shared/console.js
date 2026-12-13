// The AERO-D9 console at 1600 x 900, light mode, laid out after refs 01 and 03 (every coordinate is the reference's
// 1024 x 576 position x 1.5625). The header sits top left: an orange badge, the title, the subtitle and the status row.
// Down the left: 01 THRUST, 02 POWER, 03 FREQUENCY, 04 CORE TEMP. Down the right: 05 ATTITUDE, 06 ASSEMBLIES,
// 07 DISPLAY, 08 SUBSYSTEMS. Along the bottom runs the operation log, and callouts lead into the disc. update(s)
// redraws every live part, and every number comes from kin.js's readouts.
import {AD} from './kin.js';

export const C = {ink: '#1e1f22', ink2: '#3b3d42', mute: '#8b8a86', faint: '#d6d3cc', line: '#dedbd4', card: 'rgba(250,249,246,.92)', or: '#F2542D', orL: '#fbd9cf', green: '#2f9c63', greenL: '#d7eedf', bg: '#F6F4EF'};
export const ASSY = ['core', 'hull', 'coils', 'thrusters'];
export const ASSY_LABEL = {core: 'CORE', hull: 'HULL', coils: 'COILS', thrusters: 'THRUSTERS', hero: 'ALL'};
export const DISPLAY = ['labels', 'cutaway', 'exploded', 'turntable'];
export const DISPLAY_LABEL = {labels: 'LABELS', cutaway: 'CUTAWAY', exploded: 'EXPLODED', turntable: 'TURNTABLE'};
const S = 1.5625;
const CSS = `
#app{font-family:Inter,system-ui,sans-serif;color:${C.ink};-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.ui{position:absolute;inset:0;pointer-events:none}
.mo{font-family:'JetBrains Mono',ui-monospace,monospace}
.cd{position:absolute;background:${C.card};border:1px solid ${C.faint};border-radius:7px;box-shadow:0 1px 6px rgba(40,30,20,.04)}
.ch{position:absolute;font:500 13px Inter,sans-serif;letter-spacing:.6px;color:${C.ink};white-space:nowrap}
.ch em{font-style:normal;color:${C.mute};margin-right:5px}
.sm{position:absolute;font:500 10.5px Inter,sans-serif;letter-spacing:.8px;color:${C.ink2};white-space:nowrap}
.bt{position:absolute;height:22px;display:flex;align-items:center;justify-content:center;border:1px solid ${C.faint};border-radius:4px;background:#fdfcfa;font:500 10.2px Inter,sans-serif;letter-spacing:.7px;color:${C.ink};white-space:nowrap;box-sizing:border-box}
.tag{position:absolute;height:17px;padding:0 7px;border-radius:9px;font:600 9px Inter,sans-serif;letter-spacing:.8px;display:flex;align-items:center;justify-content:center;white-space:nowrap;box-sizing:border-box}
.cl{position:absolute;white-space:nowrap;font:600 11.5px Inter,sans-serif;letter-spacing:1px;color:${C.ink};background:rgba(246,244,239,.82);padding:1px 5px;margin:-1px 0 0 -5px;border-radius:2px}
.cx{position:absolute;white-space:nowrap}
.cx b{display:block;font:600 12.4px Inter,sans-serif;letter-spacing:1px;color:${C.ink}}
.cx b em{font-style:normal;color:${C.ink2};margin-right:6px;font-weight:500}
.cx span{display:block;font:500 9.6px Inter,sans-serif;letter-spacing:.9px;color:${C.mute};margin:3px 0 0 26px}
.cur{position:absolute;left:0;top:0;z-index:50;filter:drop-shadow(0 1px 2px rgba(0,0,0,.3))}
.ring{position:absolute;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;border:1.5px solid ${C.or};opacity:0;z-index:49}
`;
const el = (h) => {
  const d = document.createElement('div');
  d.innerHTML = h.trim();
  return d.firstElementChild;
};
const R = (v) => Math.round(v * S);

export function createConsole(app) {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
  const ui = el(`<div class="ui"></div>`);
  app.appendChild(ui);
  const add = (h) => {
    const n = el(h);
    ui.appendChild(n);
    return n;
  };
  /** a card in reference coordinates: x0, y0, x1, y1 */
  const card = (x0, y0, x1, y1, n, title) => {
    const [X, Y, W, H] = [R(x0), R(y0), R(x1 - x0), R(y1 - y0)];
    add(`<div class="cd" style="left:${X}px;top:${Y}px;width:${W}px;height:${H}px"></div>`);
    add(`<div class="ch" style="left:${X + 14}px;top:${Y + 12}px"><em>${n}</em>${title}</div>`);
    return {X, Y, W, H};
  };
  const txt = (x, y, cls, st = '', right = false) => add(`<div class="${cls}" style="position:absolute;${right ? `right:${1600 - x}px` : `left:${x}px`};top:${y}px;${st}"></div>`);

  // ------------------------------------------------------------ header (ref 01, top left)
  add(`<div style="position:absolute;left:${R(28)}px;top:${R(27)}px;width:${R(45)}px;height:${R(45)}px;background:${C.or};border-radius:6px"></div>`);
  add(`<svg style="position:absolute;left:${R(28)}px;top:${R(27)}px" width="${R(45)}" height="${R(45)}" viewBox="0 0 45 45" fill="none" stroke="#fff" stroke-width="2.1" stroke-linejoin="round"><path d="M17 21.5c0-3.4 2.4-6.2 5.5-6.2s5.5 2.8 5.5 6.2"/><ellipse cx="22.5" cy="23.4" rx="13" ry="4.4"/><path d="M13 27.4l-2.4 3.4M32 27.4l2.4 3.4M22.5 27.8v3.4"/></svg>`);
  add(`<div style="position:absolute;left:${R(87)}px;top:${R(27)}px;font-size:${R(22.6)}px;font-weight:800;letter-spacing:-.3px;line-height:1.2;color:${C.ink}">AERO<span style="margin:0 -5px 0 -3px">-</span>D9 / ORBITAL DISC</div>`);
  add(`<div style="position:absolute;left:${R(88)}px;top:${R(57)}px;font-size:${R(12.6)}px;font-weight:500;letter-spacing:1.4px;color:${C.ink2}">FIELD SIMULATOR</div>`);
  const status = add(`<div class="sm" style="left:${R(28)}px;top:${R(86)}px;font-size:11.4px;letter-spacing:.6px"></div>`);

  // ------------------------------------------------------------ 01 THRUST
  const c1 = card(27, 121, 205, 206, '01', 'THRUST');
  const thrust = txt(c1.X + 14, c1.Y + 47, '', 'font-size:31px;font-weight:700;letter-spacing:-.4px;line-height:1');
  const force = txt(c1.X + 15, c1.Y + 87, 'sm', 'font-size:11.2px');
  const dial = add(`<svg style="position:absolute;left:${c1.X + c1.W - 106}px;top:${c1.Y + 36}px" width="92" height="80"></svg>`);

  // ------------------------------------------------------------ 02 POWER
  const c2 = card(27, 217, 205, 302, '02', 'POWER');
  const pwrSegs = add(`<svg style="position:absolute;left:${c2.X + 14}px;top:${c2.Y + 40}px" width="${c2.W - 28}" height="50"></svg>`);
  const pwrMW = txt(c2.X + 14, c2.Y + c2.H - 26, 'sm', 'font-size:11.2px');
  const pwrV = txt(c2.X + c2.W - 14, c2.Y + c2.H - 26, 'sm', 'font-size:11.2px', true);

  // ------------------------------------------------------------ 03 FREQUENCY
  const c3 = card(27, 313, 205, 400, '03', 'FREQUENCY');
  const hz = txt(c3.X + c3.W - 14, c3.Y + 12, 'ch', '', true);
  const waveSvg = add(`<svg style="position:absolute;left:${c3.X + 14}px;top:${c3.Y + 38}px" width="${c3.W - 28}" height="${c3.H - 50}"></svg>`);

  // ------------------------------------------------------------ 04 CORE TEMP / GYRO RPM
  const c4 = card(27, 411, 205, 495, '04', 'CORE TEMP');
  const temp = txt(c4.X + c4.W - 14, c4.Y + 12, 'ch', '', true);
  const barsSvg = add(`<svg style="position:absolute;left:${c4.X + 14}px;top:${c4.Y + 36}px" width="${c4.W - 28}" height="${c4.H - 58}"></svg>`);
  add(`<div class="sm" style="left:${c4.X + 14}px;top:${c4.Y + c4.H - 19}px;font-size:9.4px;color:${C.mute}">GYRO</div>`);
  const rpm = txt(c4.X + c4.W - 14, c4.Y + c4.H - 20, 'sm', 'font-size:10px;font-weight:600', true);

  // ------------------------------------------------------------ 05 ATTITUDE / DEPTH
  const c5 = card(846, 121, 998, 255, '05', 'ATTITUDE / DEPTH');
  const att = add(`<svg style="position:absolute;left:${c5.X + 14}px;top:${c5.Y + 34}px" width="${c5.W - 28}" height="${c5.H - 44}"></svg>`);
  const depth = txt(c5.X + 14, c5.Y + c5.H - 30, '', 'font-size:14px;font-weight:600');
  const pitch = txt(c5.X + c5.W - 14, c5.Y + c5.H - 44, 'sm', 'font-size:11px;text-align:right;line-height:1.35', true);

  // ------------------------------------------------------------ 06 ASSEMBLIES, 07 DISPLAY
  const btn = {};
  const c6 = card(846, 266, 998, 339, '06', 'ASSEMBLIES');
  {
    const bw = (c6.W - 28 - 10) / 2;
    ASSY.forEach((k, i) => {
      const x = c6.X + 14 + (i % 2) * (bw + 10);
      const y = c6.Y + 40 + Math.floor(i / 2) * 31;
      btn[k] = add(`<div class="bt" style="left:${x}px;top:${y}px;width:${bw}px">${ASSY_LABEL[k]}</div>`);
    });
  }
  const c7 = card(846, 349, 998, 401, '07', 'DISPLAY');
  {
    const ws = [43, 51, 54, 58];
    let x = c7.X + 13;
    DISPLAY.forEach((k, i) => {
      btn[k] = add(`<div class="bt" style="left:${x}px;top:${c7.Y + 42}px;width:${ws[i]}px;font-size:8.2px;letter-spacing:.2px;height:22px;line-height:1;padding:0;overflow:visible">${DISPLAY_LABEL[k]}</div>`);
      x += ws[i] + 3;
    });
  }

  // ------------------------------------------------------------ 08 SUBSYSTEMS
  const c8 = card(846, 411, 998, 495, '08', 'SUBSYSTEMS');
  const SUBS = [['core', 'CORE INDUCTION'], ['stator', 'STATOR MATRIX'], ['gyro', 'GYROSCOPIC RING'], ['coils', 'FIELD COILS']];
  const subRows = SUBS.map(([k, n], i) => {
    const y = c8.Y + 40 + i * 21;
    add(`<div class="sm" style="left:${c8.X + 14}px;top:${y}px;font-size:10px;color:${C.mute}">0${i + 1}</div>`);
    const name = add(`<div class="sm" style="left:${c8.X + 34}px;top:${y}px;font-size:10px">${n}</div>`);
    const tag = add(`<div class="tag" style="right:${1600 - c8.X - c8.W + 12}px;top:${y - 2}px"></div>`);
    return {k, name, tag};
  });

  // ------------------------------------------------------------ operation log (bottom)
  add(`<div class="cd" style="left:${R(27)}px;top:${R(518)}px;width:${R(998 - 27)}px;height:${R(553 - 518)}px"></div>`);
  btn.play = add(`<div style="position:absolute;left:${R(31)}px;top:${R(523)}px;width:${R(22)}px;height:${R(25)}px;border-radius:4px;background:${C.or};display:flex;align-items:center;justify-content:center"></div>`);
  const tlTime = txt(R(62), R(529), 'mo', `font-size:12px;color:${C.ink2};letter-spacing:.4px`);
  const TL = {x: R(136), w: R(756 - 136)};
  const TY = R(536);
  add(`<div style="position:absolute;left:${TL.x}px;top:${TY - 1}px;width:${TL.w}px;height:2px;background:${C.faint}"></div>`);
  const tlTicks = add(`<div style="position:absolute;inset:0"></div>`);
  const tlFill = add(`<div style="position:absolute;left:${TL.x}px;top:${TY - 1}px;height:2px;background:${C.ink2}"></div>`);
  const tlKnob = add(`<div style="position:absolute;top:${TY - 6}px;width:12px;height:12px;margin-left:-6px;border-radius:50%;background:${C.ink2}"></div>`);
  const opText = txt(R(988), R(529), 'sm', 'font-size:12.2px;font-weight:500;letter-spacing:.8px;color:' + C.ink, true);

  // ------------------------------------------------------------ callouts, the pointer
  const callSvg = add(`<svg style="position:absolute;inset:0;overflow:visible" width="1600" height="900"></svg>`);
  const callG = add(`<div style="position:absolute;inset:0"></div>`);
  const ring = add(`<div class="ring"></div>`);
  const cur = add(`<div class="cur"><svg width="22" height="22" viewBox="0 0 34 34"><path d="M4 3 L30 13.5 L17.5 17.5 L13.5 30 Z" fill="#111" stroke="#fff" stroke-width="2.2" stroke-linejoin="round"/></svg></div>`);
  const centre = (n) => {
    const r = n.getBoundingClientRect();
    const a = app.getBoundingClientRect();
    const k = a.width / 1600 || 1;
    return [(r.left - a.left + r.width / 2) / k, (r.top - a.top + r.height / 2) / k];
  };
  const spots = Object.fromEntries(Object.entries(btn).map(([k, n]) => [k, centre(n)]));
  const pointer = (c) => {
    cur.style.display = c.x < 0 ? 'none' : 'block';
    cur.style.transform = `translate(${(c.x - 3).toFixed(2)}px, ${(c.y - 2).toFixed(2)}px) scale(${c.press ? 0.88 : 1})`;
    ring.style.left = `${c.ringX}px`;
    ring.style.top = `${c.ringY}px`;
    ring.style.opacity = String(c.ring * 0.85);
    ring.style.transform = `scale(${(0.35 + 0.9 * (1 - c.ring)).toFixed(3)})`;
  };
  const clock = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  let ticksFor = '';
  const mono = (s) => `font-family:'JetBrains Mono',monospace;${s}`;

  return {
    spots,
    btn,
    root: ui,
    TL,
    timeline: (k) => [TL.x + k * TL.w, TY],
    update(s) {
      const o = s.read;
      status.innerHTML = `STATUS: <span style="color:${C.or};font-weight:700">+</span> <b style="font-weight:600">${s.mode[0]}</b> &nbsp;<span style="color:${C.faint}">|</span>&nbsp; SYSTEM: <b style="font-weight:600">NOMINAL</b> &nbsp;<span style="color:${C.faint}">|</span>&nbsp; OPERATOR: <b style="font-weight:600">TANK 4 · LAB</b>`;

      // 01 thrust: value, force, a radial dial (grey track, orange arc to the force, a needle)
      thrust.innerHTML = `${Math.round(o.thrust)} <span style="font-size:19px;font-weight:600">kN</span>`;
      force.textContent = `${o.force.toFixed(1)}% FORCE`;
      {
        const cx = 46;
        const cy = 46;
        const r = 34;
        const a0 = 135;
        const span = 270;
        const k = Math.max(0, Math.min(1, o.force / 100));
        const p = (a, rr) => [cx + rr * Math.cos((a * Math.PI) / 180), cy + rr * Math.sin((a * Math.PI) / 180)];
        const arc = (a1, a2, rr) => {
          const [x1, y1] = p(a1, rr);
          const [x2, y2] = p(a2, rr);
          return `M${x1.toFixed(1)} ${y1.toFixed(1)}A${rr} ${rr} 0 ${a2 - a1 > 180 ? 1 : 0} 1 ${x2.toFixed(1)} ${y2.toFixed(1)}`;
        };
        let h = `<path d="${arc(a0, a0 + span, r)}" fill="none" stroke="#e7e4de" stroke-width="5"/>`;
        h += `<path d="${arc(a0 + span * 0.62, a0 + span * k, r)}" fill="none" stroke="${C.or}" stroke-width="5"/>`;
        for (let i = 0; i <= 20; i++) {
          const a = a0 + (span * i) / 20;
          const [x1, y1] = p(a, r - 6);
          const [x2, y2] = p(a, r - (i % 5 ? 9 : 12));
          h += `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${C.ink2}" stroke-width="${i % 5 ? 0.7 : 1.2}"/>`;
        }
        const [nx, ny] = p(a0 + span * k, r - 8);
        h += `<line x1="${cx}" y1="${cy}" x2="${nx.toFixed(1)}" y2="${ny.toFixed(1)}" stroke="${C.ink}" stroke-width="2.2" stroke-linecap="round"/><circle cx="${cx}" cy="${cy}" r="4.5" fill="${C.ink}"/><circle cx="${cx}" cy="${cy}" r="1.6" fill="#fff"/>`;
        dial.innerHTML = h;
      }

      // 02 power: a segmented cell bank with a small reserve cell, and a long gradient bar underneath
      {
        const W = c2.W - 28;
        const n = 10;
        const lit = Math.round(o.powerK * n);
        let h = '';
        for (let i = 0; i < n; i++) h += `<rect x="${i * 13}" y="2" width="10" height="18" rx="1.5" fill="${i < lit ? C.ink2 : '#e4e1da'}"/>`;
        h += `<rect x="${n * 13 - 1}" y="8" width="3" height="6" rx="1" fill="${C.ink2}"/>`;
        h += `<rect x="${W - 56}" y="2" width="56" height="18" rx="2.5" fill="none" stroke="${C.ink2}" stroke-width="1.3"/>`;
        for (let i = 0; i < 4; i++) h += `<rect x="${W - 52 + i * 12.5}" y="5.5" width="10" height="11" rx="1" fill="${i < 3 ? C.ink2 : C.or}"/>`;
        h += `<defs><linearGradient id="pg" x1="0" x2="1"><stop offset="0" stop-color="#4a4c52"/><stop offset=".62" stop-color="#8e8f93"/><stop offset=".8" stop-color="${C.or}"/><stop offset="1" stop-color="#f7b9a4"/></linearGradient></defs>`;
        h += `<rect x="0" y="30" width="${W}" height="11" rx="2" fill="#ebe8e2"/>`;
        const fillW = (W * Math.max(0.1, Math.min(1, o.powerK * 0.96))).toFixed(1);
        h += `<rect x="0" y="30" width="${fillW}" height="11" rx="2" fill="url(#pg)"/>`;
        for (let i = 1; i < 24; i++) h += `<line x1="${((W * i) / 24).toFixed(1)}" y1="30" x2="${((W * i) / 24).toFixed(1)}" y2="41" stroke="#fff" stroke-width="1.2" opacity=".75"/>`;
        pwrSegs.innerHTML = h;
      }
      pwrMW.textContent = `${o.powerMW.toFixed(1)} MW`;
      pwrV.textContent = `${o.volts.toFixed(2)} V`;

      // 03 frequency: the coil current as a waveform
      hz.textContent = `${o.hz} Hz`;
      {
        const W = c3.W - 28;
        const H = c3.H - 50;
        let p = '';
        for (let i = 0; i <= 120; i++) {
          const x = i / 120;
          p += `${i ? 'L' : 'M'}${(x * W).toFixed(1)} ${(H / 2 - s.wave(x) * H * 0.42).toFixed(1)}`;
        }
        waveSvg.innerHTML = `<line x1="0" y1="${H / 2}" x2="${W}" y2="${H / 2}" stroke="#e6e3dd" stroke-width="1"/><path d="${p}" fill="none" stroke="${C.ink}" stroke-width="1.4"/>`;
      }

      // 04 core temp: the last 16 readings as bars, and the gyro speed
      temp.textContent = `${Math.round(o.coreC)} °C`;
      {
        const W = c4.W - 28;
        const H = c4.H - 58;
        const bars = s.bars;
        const bw = W / bars.length;
        let h = `<defs><linearGradient id="tg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e5814f"/><stop offset="1" stop-color="#f6d8c8"/></linearGradient></defs>`;
        bars.forEach((v, i) => {
          const k = Math.max(0.15, Math.min(1, (v - 34) / 16));
          h += `<rect x="${(i * bw + 1).toFixed(1)}" y="${(H * (1 - k)).toFixed(1)}" width="${(bw - 2.4).toFixed(1)}" height="${(H * k).toFixed(1)}" fill="url(#tg)"/>`;
          h += `<rect x="${(i * bw + 1).toFixed(1)}" y="${(H * (1 - k)).toFixed(1)}" width="${(bw - 2.4).toFixed(1)}" height="2" fill="${i === bars.length - 1 ? C.or : '#c9683c'}"/>`;
        });
        barsSvg.innerHTML = h;
      }
      rpm.textContent = `${Math.round(o.rpm).toLocaleString('en-US')} RPM`;

      // 05 attitude: a compass ring and the pitch horizon inside it
      {
        const W = c5.W - 28;
        const cx = W / 2;
        const cy = 70;
        const r = 56;
        const ri = 42;
        let h = `<defs><clipPath id="hz"><circle cx="${cx}" cy="${cy}" r="${ri}"/></clipPath></defs>`;
        h += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="#fbfaf8" stroke="${C.ink2}" stroke-width="1.2"/>`;
        for (let i = 0; i < 72; i++) {
          const a = ((i * 5 - o.heading) * Math.PI) / 180;
          const L = i % 18 === 0 ? 8 : i % 2 ? 3 : 5;
          h += `<line x1="${(cx + Math.sin(a) * r).toFixed(1)}" y1="${(cy - Math.cos(a) * r).toFixed(1)}" x2="${(cx + Math.sin(a) * (r - L)).toFixed(1)}" y2="${(cy - Math.cos(a) * (r - L)).toFixed(1)}" stroke="${C.ink2}" stroke-width="${i % 18 ? 0.7 : 1.4}"/>`;
        }
        [['N', 0], ['E', 90], ['S', 180], ['W', 270]].forEach(([n, d]) => {
          const a = ((d - o.heading) * Math.PI) / 180;
          h += `<text x="${(cx + Math.sin(a) * (r + 9)).toFixed(1)}" y="${(cy - Math.cos(a) * (r + 9) + 3.6).toFixed(1)}" text-anchor="middle" font-size="10" font-weight="600" font-family="Inter" fill="${C.ink}">${n}</text>`;
        });
        const py = cy + o.pitch * 3.2;
        const roll = o.roll;
        h += `<g clip-path="url(#hz)"><g transform="rotate(${roll.toFixed(2)} ${cx} ${cy})"><rect x="${cx - 60}" y="${cy - 60}" width="120" height="${(py - cy + 60).toFixed(1)}" fill="#f0eee9"/><rect x="${cx - 60}" y="${py.toFixed(1)}" width="120" height="70" fill="#8d8f93"/>`;
        for (const v of [-20, -10, 10, 20]) {
          const y = py - v * 1.05;
          h += `<line x1="${cx - 13}" y1="${y.toFixed(1)}" x2="${cx + 13}" y2="${y.toFixed(1)}" stroke="${v > 0 ? C.ink2 : '#fff'}" stroke-width=".9"/><text x="${cx - 20}" y="${(y + 3).toFixed(1)}" text-anchor="end" font-size="6.6" font-family="Inter" fill="${v > 0 ? C.ink2 : '#fff'}">${Math.abs(v)}</text><text x="${cx + 20}" y="${(y + 3).toFixed(1)}" font-size="6.6" font-family="Inter" fill="${v > 0 ? C.ink2 : '#fff'}">${Math.abs(v)}</text>`;
        }
        h += `</g></g><circle cx="${cx}" cy="${cy}" r="${ri}" fill="none" stroke="${C.ink2}" stroke-width="1"/>`;
        h += `<rect x="${cx - 30}" y="${cy - 2.5}" width="20" height="5" fill="${C.or}"/><rect x="${cx + 10}" y="${cy - 2.5}" width="20" height="5" fill="${C.or}"/><path d="M${cx - 10} ${cy}L${cx} ${cy + 6}L${cx + 10} ${cy}" fill="none" stroke="${C.or}" stroke-width="2.4"/><circle cx="${cx}" cy="${cy}" r="2" fill="${C.ink}"/>`;
        att.innerHTML = h;
      }
      depth.textContent = `${o.depth.toFixed(1)} M`;
      pitch.innerHTML = `${o.pitch >= 0 ? '+' : ''}${o.pitch.toFixed(1)}°<br>PITCH`;

      // buttons: active ones filled orange
      const onBtn = (k, on) => {
        btn[k].style.background = on ? C.or : '#fdfcfa';
        btn[k].style.color = on ? '#fff' : C.ink;
        btn[k].style.borderColor = on ? C.or : C.faint;
      };
      for (const k of ASSY) onBtn(k, s.iso === k);
      for (const k of DISPLAY) onBtn(k, !!s.display[k]);
      btn.play.innerHTML = s.paused
        ? `<svg width="12" height="12" viewBox="0 0 12 12"><path d="M2.5 1.5L10.5 6L2.5 10.5Z" fill="#fff"/></svg>`
        : `<svg width="12" height="12" viewBox="0 0 12 12"><rect x="2" y="1.5" width="2.8" height="9" fill="#fff"/><rect x="7.2" y="1.5" width="2.8" height="9" fill="#fff"/></svg>`;

      // 08 subsystems: green while nominal, orange where the operator is working
      const ch = s.ch;
      const state = {
        core: s.iso === 'core' && ch.focus > 0.5 ? ['TRACKING', 1] : ['TRACKING', 0],
        stator: ch.ex > 0.3 ? ['SPOOLED', 1] : ['ACTIVE', 0],
        gyro: s.display.turntable ? ['SLEWING', 1] : ['NOMINAL', 0],
        coils: s.iso === 'coils' && ch.focus > 0.5 ? ['ISOLATED', 1] : ch.cut > 0.3 ? ['EXPOSED', 1] : ['STABLE', 0],
      };
      for (const r of subRows) {
        const [t, hot] = state[r.k];
        r.tag.textContent = t;
        r.tag.style.background = hot ? C.orL : C.greenL;
        r.tag.style.color = hot ? '#c23d1b' : '#23764a';
        r.name.style.color = hot ? C.or : C.ink2;
      }

      // operation log
      opText.textContent = s.opText;
      const key = s.ticks.join(',');
      if (key !== ticksFor) {
        ticksFor = key;
        let h = '';
        for (let i = 0; i <= 60; i++) h += `<div style="position:absolute;left:${(TL.x + (i / 60) * TL.w).toFixed(1)}px;top:${TY - (i % 10 ? 3 : 5)}px;width:1px;height:${i % 10 ? 6 : 10}px;background:${C.faint}"></div>`;
        h += s.ticks.map((k) => `<div style="position:absolute;left:${(TL.x + k * TL.w).toFixed(1)}px;top:${TY - 7}px;width:2px;height:14px;margin-left:-1px;background:${C.or};opacity:.8"></div>`).join('');
        tlTicks.innerHTML = h;
      }
      tlFill.style.width = `${(s.prog * TL.w).toFixed(1)}px`;
      tlKnob.style.left = `${(TL.x + s.prog * TL.w).toFixed(1)}px`;
      tlTime.textContent = `${clock(s.clock)} / ${clock(s.dur)}`;

      // callouts: hairline leaders (ref 01), or the exploded view's numbered leader labels (ref 03)
      let lh = '';
      let chh = '';
      for (const c of s.callouts) {
        if (c.o < 0.02 || !c.at) continue;
        const [ax, ay] = c.at;
        const [lx, ly] = c.label;
        const op = c.o.toFixed(2);
        if (c.kind === 'x') {
          const right = lx > ax;
          const kx = right ? lx - 10 : lx + c.w + 10;
          lh += `<polyline points="${ax.toFixed(1)},${ay.toFixed(1)} ${(kx + (right ? -26 : 26)).toFixed(1)},${(ly + 8).toFixed(1)} ${kx.toFixed(1)},${(ly + 8).toFixed(1)}" fill="none" stroke="${C.ink}" stroke-width="1" opacity="${op}"/><circle cx="${ax.toFixed(1)}" cy="${ay.toFixed(1)}" r="2.4" fill="${C.ink}" opacity="${op}"/>`;
          chh += `<div class="cx" style="left:${lx.toFixed(1)}px;top:${ly.toFixed(1)}px;opacity:${op}"><b><em>${c.n}</em>${c.name}</b>${c.sub ? `<span>• ${c.sub}</span>` : ''}</div>`;
        } else {
          const right = lx > ax;
          const ex = right ? lx - 6 : lx + c.w + 6;
          const ey = ly + 7;
          const mx = right ? ex - 22 : ex + 22;
          lh += `<polyline points="${ax.toFixed(1)},${ay.toFixed(1)} ${mx.toFixed(1)},${ey.toFixed(1)} ${ex.toFixed(1)},${ey.toFixed(1)}" fill="none" stroke="${C.ink}" stroke-width="1" opacity="${op}"/><circle cx="${ax.toFixed(1)}" cy="${ay.toFixed(1)}" r="2.4" fill="${C.ink}" opacity="${op}"/>`;
          chh += `<div class="cl" style="left:${lx.toFixed(1)}px;top:${ly.toFixed(1)}px;opacity:${op}">${c.name}</div>`;
        }
      }
      callSvg.innerHTML = lh;
      callG.innerHTML = chh;
      pointer(s.cursor);
    },
    pointer,
    mono,
  };
}
export {AD};
