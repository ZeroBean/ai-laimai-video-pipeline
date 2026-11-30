// 「AI来龙去脉」通用竖屏视觉组件库（1080x1920 @ 30fps，Linux / macOS / Windows 跨平台字体栈适配）
const W = 1080, H = 1920;
const ZH = "'Noto Sans CJK SC','Source Han Sans SC','PingFang SC','Microsoft YaHei UI','Microsoft YaHei',sans-serif";
const SERIF = "'Noto Serif CJK SC','Source Han Serif SC','Songti SC','SimSun',serif";
const EN = "'Bahnschrift','Liberation Sans','Arial Black','Segoe UI',sans-serif";
const HAND = "'LongCang','KaiTi','STKaiti',cursive";

// 默认配色（每期可在 kf.js 或 scenes.js 顶部覆盖 C 的主题色：颜色从当期题材主体品牌色中取）
const C = {
  paper: '#F3F4F1', paper2: '#E8EAE5', ink: '#1C1F24', sub: '#5E646C', dim: '#9AA0A8', line: '#C9CDC6',
  or: '#D97757', orL: '#F4C3AE', gr: '#76B900', grL: '#CFE8A0', yw: '#FFD43B', cy: '#38BDF8', pk: '#F472B6', white: '#FFFFFF'
};
const CAPC = { o: '#F29A74', g: '#A6E03A', y: '#FFD43B', c: '#67E8F9', p: '#F9A8D4' };
const ACCOUNT_NAME = window.ACCOUNT_NAME || 'AI来龙去脉';

const root = document.getElementById('wrap');
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const eo = x => 1 - Math.pow(1 - cl(x), 3);
const eio = x => { x = cl(x); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
const pg = (t, a, d) => cl((t - a) / Math.max(1e-6, d));
const lerp = (a, b, k) => a + (b - a) * k;
const pad4 = n => String(n).padStart(4, '0');

function div(p, st = {}, html) {
  const e = document.createElement('div');
  e.style.position = 'absolute';
  e.style.boxSizing = 'border-box';
  Object.assign(e.style, st);
  if (html !== undefined) e.innerHTML = html;
  p.appendChild(e);
  return e;
}
function img(p, src, st = {}) {
  const e = document.createElement('img');
  e.src = src;
  e.style.position = 'absolute';
  Object.assign(e.style, st);
  p.appendChild(e);
  return e;
}

const GRAIN = `url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>")`;

// 浅冷白纸底 + 柔和顶光 + 纸纹颗粒
function paper(bg) {
  root.innerHTML = '';
  root.style.background = bg || C.paper;
  div(root, { inset: 0, background: 'radial-gradient(120% 60% at 50% 20%, rgba(255,255,255,.9) 0%, rgba(255,255,255,0) 70%)' });
  div(root, { inset: 0, opacity: 0.16, mixBlendMode: 'multiply', backgroundImage: GRAIN });
}

// 深石墨暗底（适合⑤深色状态色 / ⑨暗金总图 / ⑩蓝图纸）
function darkStage(bg = '#11141A', gridCol = 'rgba(255,255,255,.045)') {
  root.innerHTML = '';
  root.style.background = bg;
  div(root, {
    inset: 0,
    backgroundImage: `linear-gradient(${gridCol} 1px, transparent 1px), linear-gradient(90deg, ${gridCol} 1px, transparent 1px)`,
    backgroundSize: '48px 48px'
  });
  div(root, { inset: 0, background: 'radial-gradient(100% 55% at 50% 24%, rgba(255,255,255,.06) 0%, rgba(0,0,0,.35) 100%)' });
}

// 单张静态实拍满屏（仅底部字幕带加渐变保可读性，不整体压暗）
function footage(src, o = {}) {
  root.innerHTML = '';
  root.style.background = '#000';
  const box = div(root, { inset: 0, overflow: 'hidden' });
  if (o.rot) {
    img(box, src, { left: '50%', top: '50%', width: (o.w || H * 1.78) + 'px', transform: `translate(-50%,-50%) rotate(${o.rot}deg) scale(${o.s || 1})`, filter: o.f || 'none' });
  } else {
    img(box, src, { left: 0, top: 0, width: '100%', height: '100%', objectFit: 'cover', objectPosition: o.pos || '50% 50%', transform: `scale(${o.s || 1})`, filter: o.f || 'none' });
  }
  if (!o.noShade) div(root, { left: 0, right: 0, bottom: 0, height: '520px', background: 'linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,.38) 100%)' });
  return box;
}

// 预抽帧视频序列（film/seq/<id>/NNNN.jpg）+ 默认缓慢推镜
function FR(id, t, hold) {
  const s = SHID[id], n = (window.SEQN && SEQN[id]) || 1;
  let tt = t - s.a;
  if (hold !== undefined) tt = Math.min(tt, hold);
  return `seq/${id}/${pad4(cl(Math.floor(tt * 30 + 1e-6), 0, n - 1) + 1)}.jpg`;
}
function PP(id, t) { const s = SHID[id]; return cl((t - s.a) / Math.max(1e-6, s.b - s.a)); }
function vid(id, t, o = {}) {
  const z = (o.z0 || 1) + (o.push === undefined ? 0.06 : o.push) * eo(PP(id, t));
  img(root, FR(id, t, o.hold), { left: 0, top: 0, width: W + 'px', height: H + 'px', objectFit: 'cover', transform: `scale(${z})`, transformOrigin: o.org || '50% 45%', filter: o.f || 'none' });
  if (o.shade !== 0) div(root, { left: 0, right: 0, bottom: 0, height: '560px', background: `linear-gradient(rgba(0,0,0,0),rgba(0,0,0,${0.38 * (o.shade || 1)}))` });
  div(root, { left: 0, right: 0, top: 0, height: '220px', background: 'linear-gradient(rgba(0,0,0,.2),rgba(0,0,0,0))' });
}

// 网页原件漫游 + 原图坐标(默认1080宽)到屏幕坐标映射 X(x)/Y(y)
function web(src, t, a, b, o) {
  const p = eo(pg(t, a, b - a)), k = lerp(o.k0 || 1, o.k1 || o.k0 || 1, p);
  const f = div(root, { left: 0, top: (o.top || 0) + 'px', width: W + 'px', height: (o.h || H) + 'px', overflow: 'hidden', background: '#fff', zIndex: o.z || 1 });
  const xCur = lerp(o.x0 || 0, o.x1 === undefined ? (o.x0 || 0) : o.x1, p);
  const yCur = lerp(o.y0 || 0, o.y1 === undefined ? (o.y0 || 0) : o.y1, p);
  img(f, src, { left: '0px', top: '0px', width: o.iw + 'px', transformOrigin: '0 0', transform: `translate(${xCur}px,${yCur}px) scale(${k})` });
  const ratio = k * o.iw / (o.nat || 1080);
  return { f, X: x => xCur + x * ratio, Y: y => (o.top || 0) + yCur + y * ratio };
}

// 带落地阴影的网页原件卡片块
function page(src, x, y, w, h, o = {}) {
  const b = div(root, { left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px', overflow: 'hidden', background: '#fff', boxShadow: o.flat ? 'none' : '0 30px 80px rgba(0,0,0,.28)', borderRadius: (o.r || 0) + 'px', transform: `rotate(${o.rot || 0}deg)`, zIndex: o.z || 5 });
  img(b, src, { left: (o.ix || 0) + 'px', top: (o.iy || 0) + 'px', width: (o.iw || w) + 'px' });
  return b;
}

// 时间触发的动效标注：荧光笔扫过、框选、来源条、印章、砸大字、滚动数字
function marker(t, t0, x, y, w, h, col, o = {}) {
  if (t < t0) return;
  const p = eo(pg(t, t0, o.d || 0.35));
  div(root, { left: x + 'px', top: y + 'px', width: w * p + 'px', height: h + 'px', background: col, opacity: o.a || 0.5, mixBlendMode: 'multiply', borderRadius: '4px', zIndex: o.z || 4 });
}
function boxT(t, t0, x, y, w, h, col, o = {}) {
  if (t < t0) return;
  const p = eo(pg(t, t0, o.d || 0.3));
  div(root, { left: (x - 8) + 'px', top: (y - 8) + 'px', width: (w + 16) + 'px', height: (h + 16) + 'px', border: `6px solid ${col}`, borderRadius: '10px', opacity: p, transform: `scale(${1.25 - 0.25 * p})`, zIndex: o.z || 9 });
}
function tagT(t, t0, x, y, s, o = {}) {
  if (t < t0) return null;
  const p = eo(pg(t, t0, 0.3));
  return div(root, { left: x + 'px', top: y + 'px', padding: '8px 18px', borderRadius: '10px', background: o.dark ? 'rgba(0,0,0,.55)' : C.ink, font: `700 26px ${ZH}`, color: '#fff', opacity: p, transform: `translateY(${16 * (1 - p)}px)`, zIndex: o.z || 20, whiteSpace: 'nowrap' }, s);
}
function stamp(x, y, txt, col, o = {}) {
  return div(root, { left: x + 'px', top: y + 'px', padding: '10px 22px', border: `5px solid ${col}`, borderRadius: '12px', color: col, font: `900 ${o.fs || 46}px ${ZH}`, transform: `rotate(${o.rot || -8}deg)`, background: o.bg || 'rgba(255,255,255,.72)', opacity: 0.95, zIndex: o.z || 20, letterSpacing: '2px' }, txt);
}
function stampT(t, t0, x, y, s, col, o = {}) {
  if (t < t0) return;
  const p = eo(pg(t, t0, 0.22));
  const e = stamp(x, y, s, col, o);
  e.style.opacity = p;
  e.style.transform = `rotate(${o.rot || -8}deg) scale(${1.6 - 0.6 * p})`;
}
function bigT(t, t0, x, y, html, o = {}) {
  if (t < t0) return null;
  const p = eo(pg(t, t0, o.d || 0.25));
  return div(root, {
    left: x + 'px', top: y + 'px', width: (o.w || 980) + 'px', textAlign: o.al || 'left',
    font: `${o.fw || 900} ${o.fs || 120}px/${o.lh || 1.12} ${o.ff || ZH}`,
    color: o.col || '#fff',
    webkitTextStroke: o.st === 0 ? '0' : `${o.st || 12}px #111317`,
    paintOrder: 'stroke fill', opacity: p,
    transform: `scale(${1 + (o.kk === undefined ? 0.15 : o.kk) * (1 - p)})`,
    transformOrigin: o.org || '50% 50%', zIndex: o.z || 12, whiteSpace: o.wrap ? 'normal' : 'nowrap',
    letterSpacing: (o.ls || 0) + 'px'
  }, html);
}
const num = (t, t0, v, d = 0.8) => Math.round(v * eo(pg(t, t0, d)));
function mock(x = 56, y = 180, txt = '界面示意') {
  div(root, { left: x + 'px', top: y + 'px', padding: '5px 12px', borderRadius: '8px', background: 'rgba(28,31,36,.08)', font: `600 21px ${ZH}`, color: '#7A8088', zIndex: 30 }, txt);
}
function srcTag(x, y, s, o = {}) {
  div(root, { left: x + 'px', top: y + 'px', padding: '6px 14px', borderRadius: '8px', background: o.dark ? 'rgba(0,0,0,.55)' : 'rgba(255,255,255,.85)', font: `600 22px ${ZH}`, color: o.dark ? '#E6E8EB' : '#4A5058', zIndex: 30 }, s);
}

// SVG 画布辅助
function svgRoot(zIndex = 3) {
  const NS = 'http://www.w3.org/2000/svg';
  const sv = document.createElementNS(NS, 'svg');
  sv.setAttribute('width', W);
  sv.setAttribute('height', H);
  sv.style.position = 'absolute';
  sv.style.left = '0';
  sv.style.top = '0';
  sv.style.zIndex = String(zIndex);
  root.appendChild(sv);
  const el = (n, a = {}, par) => {
    const e = document.createElementNS(NS, n);
    for (const k in a) e.setAttribute(k, a[k]);
    (par || sv).appendChild(e);
    return e;
  };
  el('defs', {}).innerHTML = `<pattern id="hatch" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="14" height="14" fill="${C.paper2}"/><line x1="0" y1="0" x2="0" y2="14" stroke="#B9BEB6" stroke-width="5"/></pattern><filter id="sh" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="6" stdDeviation="7" flood-opacity=".22"/></filter>`;
  return el;
}
function txt(el, x, y, s, o = {}) {
  const t = el('text', { x, y, fill: o.c || C.ink, 'font-size': o.fs || 28, 'font-family': o.en ? EN : ZH, 'font-weight': o.fw || 700, 'text-anchor': o.a || 'middle', opacity: o.op === undefined ? 1 : o.op });
  t.textContent = s;
  return t;
}

// 账号统一 HUD：右上角角标 + 底部细进度条 + 白字粗描边单行中文字幕
const STROKE = { webkitTextStroke: '12px #111317', paintOrder: 'stroke fill' };
function hud(progress) {
  div(root, { right: '56px', top: '84px', font: `900 32px ${ZH}`, color: C.white, ...STROKE, webkitTextStroke: '7px #111317', zIndex: 50 }, ACCOUNT_NAME);
  div(root, { left: 0, bottom: 0, height: '6px', width: (W * cl(progress)) + 'px', background: '#fff', boxShadow: '0 0 0 1px rgba(0,0,0,.25)', opacity: 0.9, zIndex: 50 });
}
function caption(html, top) {
  div(root, { left: '30px', right: '30px', top: (top || 1560) + 'px', textAlign: 'center', font: `900 66px/1.25 ${ZH}`, color: C.white, ...STROKE, zIndex: 40 }, html);
}
function caps(t) {
  if (!window.TL) return;
  for (const L of TL) {
    for (let i = 0; i < L.scr.length; i++) {
      const s = L.scr[i], nx = L.scr[i + 1], end = nx ? nx.t : L.e + 0.22;
      if (t >= s.t && t < end) {
        caption(s.p.map(([x, k]) => (k && CAPC[k]) ? `<span style="color:${CAPC[k]}">${x}</span>` : x).join(''));
        return;
      }
    }
  }
}
const OR = s => `<span style="color:${C.or}">${s}</span>`, GN = s => `<span style="color:${C.gr}">${s}</span>`, YW = s => `<span style="color:${C.yw}">${s}</span>`;
