// The SC-8 console at 1600 x 900: the orange badge and title, drive load and the sim's meta row, gait, tail strike and
// leg servos down the left, claw grip, assemblies, display and subsystems down the right, the operation log along the
// bottom, the mode line in the viewport and the labels with leaders into the robot. update(s) redraws every live part
// from the frame's state; every number comes from kin.js's pose.
import {LEGS, SC} from './kin.js';

export const C = {ink: '#1d1c1a', mute: '#9a948b', faint: '#d8d3cb', line: '#e9e5de', panel: 'rgba(253,252,250,.94)', or: '#e8512a', green: '#2e9e68', dark: '#24252a'};
export const ASSY = ['hero', 'clawL', 'tail', 'legL2', 'carapace', 'sensors', 'strike'];
export const ASSY_LABEL = {hero: 'HERO', clawL: 'CLAW L', tail: 'TAIL', legL2: 'LEG L2', carapace: 'CARAPACE', sensors: 'SENSORS', strike: 'STRIKE'};
export const DISPLAY = ['labels', 'exploded', 'turntable', 'trace', 'walk'];
export const DISPLAY_LABEL = {labels: 'LABELS', exploded: 'EXPLODED', turntable: 'TURNTABLE', trace: 'GAIT TRACE', walk: 'WALK'};
const SUBS = [
  ['sensors', 'SENSOR HEAD', '1 MAIN + 2 LATERAL OPTICS'],
  ['clawL', 'CLAW DRIVES', '2 CHELAE · 4-GEAR TRAINS'],
  ['carapace', 'CARAPACE CORE', '7 PLATES · SEALED CHASSIS'],
  ['tail', 'TAIL ACTUATORS', '5 LINKS · 6 SERVOS'],
  ['legL2', 'LEG SERVOS', '8 LEGS · 3 JOINTS EACH'],
  ['strike', 'STINGER', 'BLADE LOCK · PUMP'],
];
const CSS = `
#app{font-family:Inter,system-ui,sans-serif;color:${C.ink};-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.ui{position:absolute;inset:0;pointer-events:none}
.mo{font-family:'JetBrains Mono',ui-monospace,monospace}
.cp{position:absolute;background:${C.panel};border:1px solid ${C.line};border-radius:6px;box-shadow:0 2px 12px rgba(60,40,20,.06)}
.ph{position:absolute;display:flex;align-items:center;gap:8px;font:700 10.4px 'JetBrains Mono',monospace;letter-spacing:1.8px}
.ph i{display:block;width:3px;height:12px;background:${C.or}}
.pn{position:absolute;font:500 9.4px 'JetBrains Mono',monospace;color:${C.mute};letter-spacing:1px}
.sm{font:500 9px 'JetBrains Mono',monospace;letter-spacing:1.5px;color:${C.mute};text-transform:uppercase;white-space:nowrap}
.v{font:700 11px 'JetBrains Mono',monospace;letter-spacing:.6px;white-space:nowrap}
.bt{position:absolute;height:23px;padding:0 9px;display:flex;align-items:center;justify-content:center;border:1px solid ${C.faint};border-radius:4px;background:#fff;font:700 9.3px 'JetBrains Mono',monospace;letter-spacing:1.2px;color:${C.ink};white-space:nowrap}
.chip{position:absolute;height:15px;padding:0 6px;border-radius:3px;font:700 8px 'JetBrains Mono',monospace;letter-spacing:1px;color:#fff;display:flex;align-items:center;justify-content:center;white-space:nowrap}
.call{position:absolute;white-space:nowrap;background:rgba(253,252,250,.9);padding:3px 7px 3px 5px;border-radius:3px;margin:-3px 0 0 -5px}
.call b{display:flex;align-items:center;gap:6px;font:700 9.4px 'JetBrains Mono',monospace;letter-spacing:1.3px;color:${C.ink}}
.call b i{display:block;width:6px;height:6px;background:${C.or}}
.call span{display:block;font:500 7.9px 'JetBrains Mono',monospace;letter-spacing:1.2px;color:${C.mute};margin:2px 0 0 12px}
.cur{position:absolute;left:0;top:0;z-index:50;filter:drop-shadow(0 1px 2px rgba(0,0,0,.3))}
.ring{position:absolute;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;border:1.5px solid ${C.or};opacity:0;z-index:49}
`;
const el = (h) => {
  const d = document.createElement('div');
  d.innerHTML = h.trim();
  return d.firstElementChild;
};
const f1 = (x) => (Math.round(x * 10) / 10).toFixed(1);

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
  const panel = (x, y, w, h, title, n) => {
    add(`<div class="cp" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px"></div>`);
    add(`<div class="ph" style="left:${x + 14}px;top:${y + 13}px"><i></i>${title}</div>`);
    add(`<div class="pn" style="right:${1600 - x - w + 14}px;top:${y + 14}px">${n}</div>`);
  };
  const txt = (x, y, cls, style = '', right = false) => add(`<div class="${cls}" style="position:absolute;${right ? `right:${1600 - x}px` : `left:${x}px`};top:${y}px;${style}"></div>`);
  const hr = (x, y, w) => add(`<div style="position:absolute;left:${x}px;top:${y}px;width:${w}px;height:1px;background:${C.line}"></div>`);
  const bar = (x, y, w, h = 5) => {
    add(`<div style="position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${h}px;background:#eeeae4;border-radius:2px"></div>`);
    const f = add(`<div style="position:absolute;left:${x}px;top:${y}px;height:${h}px;border-radius:2px"></div>`);
    return (k, col = C.ink) => {
      f.style.width = `${(Math.max(0, Math.min(1, k)) * w).toFixed(1)}px`;
      f.style.background = col;
    };
  };

  // ------------------------------------------------------------ header
  add(`<div style="position:absolute;left:0;top:0;width:160px;height:88px;background:${C.or}"></div>`);
  add(`<svg style="position:absolute;left:26px;top:26px" width="40" height="36" viewBox="0 0 40 36" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round"><ellipse cx="20" cy="22" rx="6" ry="8"/><path d="M20 14c0-6 6-10 11-8 4 2 3 7 0 8"/><path d="M14 18l-8-4M14 22H5M14 26l-8 4M26 18l8-4M26 22h9M26 26l8 4M16 30l-4 5M24 30l4 5"/></svg>`);
  add(`<div class="mo" style="position:absolute;left:80px;top:34px;color:#fff;font-size:16px;font-weight:600;letter-spacing:3px">SC-8</div>`);
  add(`<div class="sm" style="position:absolute;left:182px;top:20px;letter-spacing:2.2px">ROBOTIC SCORPION · ARMOURED GROUND UNIT</div>`);
  add(`<div style="position:absolute;left:181px;top:34px;font-size:32px;font-weight:700;letter-spacing:-.6px;line-height:1">Telson SC-8 <span style="color:${C.or};font-weight:400">/</span></div>`);
  add(`<div class="mo" style="position:absolute;left:182px;top:72px;font-size:10.6px;letter-spacing:2.2px;color:#6b665e">OCTOPOD WALKER / FIELD SIMULATOR</div>`);
  add(`<div class="sm" style="position:absolute;left:700px;top:22px">DRIVE LOAD</div>`);
  const loadPct = txt(1030, 22, 'mo', `font-size:9.6px;font-weight:700`, true);
  const loadTicks = [];
  for (let i = 0; i < 40; i++) loadTicks.push(add(`<div style="position:absolute;left:${700 + i * 8.25}px;top:37px;width:5px;height:11px;background:#e6e1d9"></div>`));
  add(`<div class="sm" style="position:absolute;left:700px;top:54px;font-size:7.6px">IDLE</div><div class="sm" style="position:absolute;left:845px;top:54px;font-size:7.6px">CRUISE</div>`);
  add(`<div class="sm" style="position:absolute;left:1013px;top:54px;font-size:7.6px">MAX</div>`);
  const meta = [['SIM ID', 1085], ['RUNTIME', 1195], ['STATUS', 1305], ['OPERATOR', 1460]].map(([n, x]) => {
    add(`<div class="sm" style="position:absolute;left:${x}px;top:22px">${n}</div>`);
    add(`<div style="position:absolute;left:${x - 14}px;top:20px;width:1px;height:40px;background:${C.line}"></div>`);
    return txt(x, 39, 'v');
  });
  meta[0].textContent = 'SC8-0730';
  meta[3].textContent = 'BAY 2 · M.V.';
  {
    let h = '';
    for (let c = 0; c < 22; c++) h += `<path d="M${c * 24 + 4} 0v8M${c * 24} 4h8" stroke="${C.or}" stroke-width="1" opacity=".55"/>`;
    add(`<svg style="position:absolute;left:640px;top:84px" width="540" height="10">${h}</svg>`);
  }

  // ------------------------------------------------------------ 01 gait
  panel(25, 108, 287, 224, 'GAIT', '01');
  const gaitHz = txt(39, 134, '', 'font-size:26px;font-weight:700;letter-spacing:-.5px');
  add(`<div class="sm" style="position:absolute;left:39px;top:166px">STRIDE RATE</div>`);
  const gaitV = txt(298, 140, '', 'font-size:17px;font-weight:700', true);
  add(`<div class="sm" style="position:absolute;right:${1600 - 298}px;top:166px">MM/S</div>`);
  const gaitSvg = add(`<svg style="position:absolute;left:39px;top:184px" width="259" height="104"></svg>`);
  hr(39, 296, 259);
  add(`<div class="sm" style="position:absolute;left:39px;top:307px">PATTERN</div>`);
  const gaitPat = txt(100, 305, 'v', 'font-size:10px');
  add(`<div class="sm" style="position:absolute;left:228px;top:307px">DUTY</div>`);
  const gaitDuty = txt(298, 305, 'v', 'font-size:10px', true);

  // ------------------------------------------------------------ 02 tail strike
  panel(25, 346, 287, 146, 'TAIL CURL', '02');
  const curl = txt(39, 372, '', 'font-size:26px;font-weight:700;letter-spacing:-.5px');
  add(`<div class="sm" style="position:absolute;left:39px;top:404px">Σ 5 JOINTS</div>`);
  const gauge = add(`<svg style="position:absolute;left:186px;top:370px" width="104" height="58"></svg>`);
  hr(39, 432, 259);
  const tailVals = [['VELOCITY', 39], ['TORQUE', 128], ['BLADE', 222]].map(([n, x]) => {
    add(`<div class="sm" style="position:absolute;left:${x}px;top:443px">${n}</div>`);
    return txt(x, 459, 'v');
  });

  // ------------------------------------------------------------ 03 leg servos
  panel(25, 506, 287, 238, 'LEG SERVOS', '03');
  add(`<div class="sm" style="position:absolute;left:39px;top:535px">LOAD PER LEG · KNEE TORQUE</div>`);
  const legChip = add(`<div class="chip" style="left:244px;top:532px;width:56px"></div>`);
  const legRows = LEGS.map((L, i) => {
    const y = 558 + i * 22.5;
    add(`<div class="v" style="position:absolute;left:39px;top:${y}px;font-size:10px">${L.id}</div>`);
    const b = bar(70, y + 4, 180, 5);
    const v = txt(298, y, 'v', 'font-size:10px', true);
    return {b, v};
  });

  // ------------------------------------------------------------ 04 claw grip
  panel(1288, 108, 287, 196, 'CLAW GRIP', '04');
  const grip = txt(1302, 134, '', 'font-size:26px;font-weight:700;letter-spacing:-.5px');
  add(`<div class="sm" style="position:absolute;left:1302px;top:166px">GRIP FORCE</div>`);
  const spark = add(`<svg style="position:absolute;left:1410px;top:134px" width="150" height="40"></svg>`);
  const claws = [['CLAW L', 192], ['CLAW R', 214]].map(([n, y]) => {
    add(`<div class="sm" style="position:absolute;left:1302px;top:${y}px">${n}</div>`);
    const b = bar(1358, y + 4, 156, 5);
    const v = txt(1561, y - 1, 'v', 'font-size:10px', true);
    return {b, v};
  });
  hr(1302, 240, 259);
  add(`<div class="sm" style="position:absolute;left:1302px;top:254px">MODE</div>`);
  const gripMode = txt(1350, 252, 'v', 'font-size:10px');
  add(`<div class="sm" style="position:absolute;left:1440px;top:254px">FINGER</div>`);
  const gripFing = txt(1561, 252, 'v', 'font-size:10px', true);
  add(`<div class="sm" style="position:absolute;left:1302px;top:276px;font-size:7.8px;color:#b5aea4">${SC.gripMax} N MAX · 0.9 N·M × 2.4 ÷ 70 MM</div>`);

  // ------------------------------------------------------------ 05 assemblies, 06 display
  const btn = {};
  const btnRow = (keys, labels, x0, y, wmax = 259) => {
    let x = x0;
    let yy = y;
    for (const k of keys) {
      const w = Math.round(labels[k].length * 7.0 + 20);
      if (x + w > x0 + wmax) {
        x = x0;
        yy += 30;
      }
      btn[k] = add(`<div class="bt" style="left:${x}px;top:${yy}px;width:${w}px">${labels[k]}</div>`);
      x += w + 6;
    }
  };
  panel(1288, 318, 287, 116, 'ASSEMBLIES', '05');
  btnRow(ASSY, ASSY_LABEL, 1302, 350);
  panel(1288, 448, 287, 100, 'DISPLAY', '06');
  btnRow(DISPLAY, DISPLAY_LABEL, 1302, 480);

  // ------------------------------------------------------------ 07 subsystems
  panel(1288, 562, 287, 182, 'SUBSYSTEMS', '07');
  const subRows = SUBS.map(([k, n, sub], i) => {
    const y = 590 + i * 25;
    const mark = add(`<div style="position:absolute;left:1296px;top:${y}px;width:2px;height:20px;background:${C.or};opacity:0"></div>`);
    add(`<div class="sm" style="position:absolute;left:1302px;top:${y + 1}px;font-size:8px">0${i + 1}</div>`);
    const name = add(`<div class="v" style="position:absolute;left:1322px;top:${y - 1}px;font-size:9.6px">${n}</div>`);
    add(`<div class="sm" style="position:absolute;left:1322px;top:${y + 12}px;font-size:7.4px">${sub}</div>`);
    const chip = add(`<div class="chip" style="right:${1600 - 1561}px;top:${y + 1}px;width:62px"></div>`);
    return {k, mark, name, chip};
  });

  // ------------------------------------------------------------ 08 operation log
  panel(330, 762, 940, 98, 'OPERATION LOG', '08');
  btn.play = add(`<div class="bt" style="left:346px;top:794px;width:40px;height:40px;border-radius:50%;border:none;background:${C.or};color:#fff;font-size:13px"></div>`);
  add(`<div class="sm" style="position:absolute;left:404px;top:792px">DEPLOY</div>`);
  add(`<div class="sm" style="position:absolute;right:${1600 - 1254}px;top:792px">RECALL</div>`);
  const opText = add(`<div class="mo" style="position:absolute;left:470px;width:720px;top:791px;text-align:center;font-size:9.6px;font-weight:700;letter-spacing:1.6px;color:${C.or}"></div>`);
  const TL = {x: 406, w: 846};
  add(`<div style="position:absolute;left:${TL.x}px;top:816px;width:${TL.w}px;height:3px;background:#eeeae4;border-radius:2px"></div>`);
  const tlTicks = add(`<div style="position:absolute;inset:0"></div>`);
  const tlFill = add(`<div style="position:absolute;left:${TL.x}px;top:816px;height:3px;background:${C.or};border-radius:2px"></div>`);
  const tlKnob = add(`<div style="position:absolute;top:810px;width:15px;height:15px;margin-left:-7.5px;border-radius:50%;background:#fff;border:2px solid ${C.or};box-sizing:border-box"></div>`);
  const tlTime = txt(404, 832, 'mo', `font-size:9.4px;color:${C.mute};letter-spacing:1px`);
  const tlCount = txt(1254, 832, 'sm', '', true);

  // ------------------------------------------------------------ viewport notes, footer, mode line
  add(`<div class="sm" style="position:absolute;left:346px;top:100px;letter-spacing:2px">MODEL SC-8 · REV B</div>`);
  const isoNote = txt(1266, 100, 'sm', 'letter-spacing:2px', true);
  add(`<div class="sm" style="position:absolute;left:25px;top:880px;letter-spacing:2.2px">FIELD SIMULATOR &nbsp;·&nbsp; PROCEDURAL MODEL &nbsp;·&nbsp; 8 LEGS &nbsp;·&nbsp; 2 CLAWS &nbsp;·&nbsp; 5 TAIL LINKS</div>`);
  add(`<div class="sm" style="position:absolute;right:25px;top:880px;letter-spacing:2.2px">TELSON DYNAMICS · DESERT LAB <span style="color:${C.or}">//////</span></div>`);
  add(`<div class="sm" style="position:absolute;left:346px;top:664px;letter-spacing:2px">OPERATION MODE</div>`);
  const modeT = add(`<div style="position:absolute;left:344px;top:678px;font-size:30px;font-weight:800;letter-spacing:-.4px;color:${C.or};line-height:1"></div>`);
  const modeS = txt(346, 714, 'sm', 'letter-spacing:2px');

  // ------------------------------------------------------------ labels, the pointer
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

  return {
    spots,
    btn,
    root: ui,
    TL,
    timeline: (k) => [TL.x + k * TL.w, 817],
    update(s) {
      const P = s.pose;
      const ch = s.ch;
      // header
      const n = Math.round(P.driveLoad * 40);
      loadTicks.forEach((t, i) => (t.style.background = i < n ? (i > 30 ? C.or : C.ink) : '#e6e1d9'));
      loadPct.textContent = `${Math.round(P.driveLoad * 100)}%`;
      meta[1].textContent = `00:${clock(s.runtime)}`;
      meta[2].innerHTML = `<span style="color:${C.or}">●</span> ${s.mode[0]}`;

      // gait: rate, ground speed, the contact history of every foot (stance dark, swing orange), pattern, duty
      gaitHz.innerHTML = `${f1(P.stride)}<span style="font-size:12px;font-weight:600;color:${C.mute}"> HZ</span>`;
      gaitV.textContent = `${Math.round(P.speed)}`;
      {
        let h = '';
        const H = s.gaitHist;
        const N = H.length;
        LEGS.forEach((L, i) => {
          const y = 4 + i * 12.5;
          h += `<text x="0" y="${y + 6}" font-size="7" font-family="JetBrains Mono" fill="${C.mute}">${L.id}</text>`;
          let run = null;
          for (let k = 0; k <= N; k++) {
            const v = k < N ? H[k][i] : -1;
            if (run && run.v !== v) {
              const x0 = 18 + (run.k / N) * 240;
              const x1 = 18 + (k / N) * 240;
              h += `<rect x="${x0.toFixed(1)}" y="${y}" width="${Math.max(0.5, x1 - x0 - 0.8).toFixed(1)}" height="6" fill="${run.v ? C.ink : C.or}"/>`;
              run = null;
            }
            if (!run && k < N) run = {k, v};
          }
        });
        h += `<text x="18" y="103" font-size="6.6" font-family="JetBrains Mono" fill="${C.mute}">−4 S</text><text x="258" y="103" text-anchor="end" font-size="6.6" font-family="JetBrains Mono" fill="${C.mute}">NOW</text>`;
        gaitSvg.innerHTML = h;
      }
      gaitPat.textContent = ch.walk > 0.05 ? `TETRAPOD · ${P.onGround} FEET` : `STANCE · ${P.onGround} FEET`;
      gaitDuty.textContent = ch.walk > 0.05 ? `${Math.round(SC.duty * 100)}%` : '100%';

      // tail: the curl, a gauge of it, velocity, the base torque, the blade lock
      curl.innerHTML = `${Math.round(P.tail.curl)}<span style="font-size:14px;color:${C.mute}">°</span>`;
      {
        const k = Math.max(0, Math.min(1, (P.tail.curl - 180) / 120));
        const ang = Math.PI * (1 - k);
        const cx = 52;
        const cy = 52;
        const R = 42;
        const px = cx + R * Math.cos(ang);
        const py = cy - R * Math.sin(ang);
        gauge.innerHTML = `<path d="M${cx - R} ${cy}A${R} ${R} 0 0 1 ${cx + R} ${cy}" fill="none" stroke="#eeeae4" stroke-width="7"/><path d="M${cx - R} ${cy}A${R} ${R} 0 0 1 ${px.toFixed(1)} ${py.toFixed(1)}" fill="none" stroke="${C.or}" stroke-width="7"/><line x1="${cx}" y1="${cy}" x2="${(cx + (R - 12) * Math.cos(ang)).toFixed(1)}" y2="${(cy - (R - 12) * Math.sin(ang)).toFixed(1)}" stroke="${C.ink}" stroke-width="2"/><circle cx="${cx}" cy="${cy}" r="3.5" fill="${C.ink}"/><text x="6" y="58" font-size="6.6" font-family="JetBrains Mono" fill="${C.mute}">180</text><text x="98" y="58" text-anchor="end" font-size="6.6" font-family="JetBrains Mono" fill="${C.mute}">300</text>`;
      }
      tailVals[0].textContent = `${Math.round(Math.abs(s.tailVel))} °/S`;
      tailVals[1].textContent = `${P.tailTorque.toFixed(2)} N·M`;
      const free = Math.abs(ch.strike) > 0.02;
      tailVals[2].textContent = free ? 'FREE' : 'LOCKED';
      tailVals[2].style.color = free ? C.or : C.ink;

      // leg servos
      const walking = ch.walk > 0.05;
      legChip.textContent = walking ? 'WALKING' : 'HOLDING';
      legChip.style.background = walking ? C.or : C.green;
      P.legs.forEach((l, i) => {
        legRows[i].b(l.servo, l.stance ? C.ink : C.or);
        legRows[i].v.textContent = l.stance ? `${Math.round(l.servo * 100)}%` : 'SWING';
      });

      // claw grip
      grip.innerHTML = `${Math.round(P.grip)}<span style="font-size:12px;font-weight:600;color:${C.mute}"> N</span>`;
      {
        const H = s.gripHist;
        let p = '';
        H.forEach((g, i) => (p += `${i ? 'L' : 'M'}${((i / (H.length - 1)) * 148 + 1).toFixed(1)} ${(36 - (g / SC.gripMax) * 30).toFixed(1)}`));
        spark.innerHTML = `<path d="${p}" fill="none" stroke="${C.or}" stroke-width="1.4"/>`;
      }
      claws[0].b(P.clawL.aperture / SC.apertureMax, P.clawL.aperture > 14 ? C.or : C.ink);
      claws[0].v.textContent = `${Math.round(P.clawL.aperture)}°`;
      claws[1].b(P.clawR.aperture / SC.apertureMax, C.ink);
      claws[1].v.textContent = `${Math.round(P.clawR.aperture)}°`;
      gripMode.textContent = P.clawL.aperture > 14 ? 'OPEN' : 'HOLD';
      gripMode.style.color = P.clawL.aperture > 14 ? C.or : C.ink;
      gripFing.textContent = `${SC.finger} MM`;

      // buttons
      const onBtn = (k, on) => {
        btn[k].style.background = on ? C.or : '#fff';
        btn[k].style.color = on ? '#fff' : C.ink;
        btn[k].style.borderColor = on ? C.or : C.faint;
      };
      for (const k of ASSY) onBtn(k, s.iso === k);
      for (const k of DISPLAY) onBtn(k, !!s.display[k]);

      // subsystems: the active one marked, its chip says what it is doing
      const state = {
        sensors: ['TRACKING', C.green],
        clawL: P.clawL.aperture > 14 ? ['OPEN', C.or] : ['CLOSED', C.green],
        carapace: ch.apart.carapace > 0.05 ? ['OPEN', C.or] : ['SEALED', C.green],
        tail: ch.apart.tail > 0.05 ? ['APART', C.or] : ['READY', C.green],
        legL2: walking ? ['WALKING', C.or] : ch.liftL2 > 0.05 ? ['L2 LIFT', C.or] : ['HOLDING', C.green],
        strike: free ? ['ARMED', C.or] : ['LOCKED', C.green],
      };
      if (ch.apart.sensors > 0.05) state.sensors = ['APART', C.or];
      for (const r of subRows) {
        const [t, c] = state[r.k];
        r.chip.textContent = t;
        r.chip.style.background = c;
        const on = s.iso === r.k;
        r.mark.style.opacity = on ? 1 : 0;
        r.name.style.color = on ? C.or : C.ink;
      }

      // operation log
      btn.play.innerHTML = s.paused ? '▶' : '❚❚';
      opText.textContent = s.opText;
      const key = s.ticks.join(',');
      if (key !== ticksFor) {
        ticksFor = key;
        tlTicks.innerHTML = s.ticks.map((k) => `<div style="position:absolute;left:${(TL.x + k * TL.w).toFixed(1)}px;top:812px;width:1px;height:11px;background:${C.faint}"></div>`).join('');
      }
      tlFill.style.width = `${(s.prog * TL.w).toFixed(1)}px`;
      tlKnob.style.left = `${(TL.x + s.prog * TL.w).toFixed(1)}px`;
      tlTime.textContent = `${clock(s.clock)} / ${clock(s.dur)}`;
      tlCount.textContent = `${s.ticks.length} OPERATOR ACTIONS`;

      isoNote.textContent = `ISOLATE · ${ASSY_LABEL[s.iso] ?? 'ALL'}`;
      modeT.textContent = s.mode[0];
      modeS.textContent = s.mode[1];

      // labels: an orange square, the name, the note, a thin leader to the part
      let lh = '';
      let chh = '';
      for (const c of s.callouts) {
        if (c.o < 0.02 || !c.at) continue;
        const [ax, ay] = c.at;
        const [lx, ly] = c.label;
        const right = lx > ax;
        const ex = right ? lx - 4 : lx + c.w + 4;
        lh += `<polyline points="${ax.toFixed(1)},${ay.toFixed(1)} ${ex.toFixed(1)},${(ly + 5).toFixed(1)}" fill="none" stroke="${C.or}" stroke-width=".9" opacity="${c.o.toFixed(2)}"/><circle cx="${ax.toFixed(1)}" cy="${ay.toFixed(1)}" r="2.4" fill="${C.or}" opacity="${c.o.toFixed(2)}"/>`;
        chh += `<div class="call" style="left:${lx.toFixed(1)}px;top:${(ly - 1).toFixed(1)}px;opacity:${c.o.toFixed(2)}"><b><i></i>${c.name}</b><span>${c.sub}</span></div>`;
      }
      callSvg.innerHTML = lh;
      callG.innerHTML = chh;
      pointer(s.cursor);
    },
    pointer,
  };
}
