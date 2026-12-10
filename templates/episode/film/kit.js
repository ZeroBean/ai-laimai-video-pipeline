// 「AI来龙去脉」通用竖屏视觉组件库（1080x1920 @ 30fps，Linux / macOS / Windows 跨平台字体栈适配）
const W = 1080, H = 1920;
const ZH = "'Noto Sans CJK SC','Source Han Sans SC','PingFang SC','Microsoft YaHei UI','Microsoft YaHei',sans-serif";
const SERIF = "'Noto Serif CJK SC','Source Han Serif SC','Songti SC','SimSun',serif";
const EN = "'Bahnschrift','Liberation Sans','Arial Black','Segoe UI',sans-serif";
const HAND = "'LongCang','KaiTi','STKaiti',cursive";

// 默认配色（每期可在 kf.js 或 scenes.js 顶部覆盖 C 的主题色：颜色从当期题材主体品牌色中取）
const C = {
  paper: '#F3F4F1', paper2: '#E8EAE5', ink: '#1C1F24', sub: '#5E646C', dim: '#9AA0A8', line: '#C9CDC6',
  or: '#D97757', orL: '#F4C3AE', gr: '#76B900', grL: '#CFE8A0', yw: '#FFD43B', cy: '#38BDF8', pk: '#F472B6', white: '#FFFFFF',
  // 原理暗底双色语义默认色：暖橙=AI/待证/异常，翠绿=验证通过/基准，警示红=报错
  amber: '#FF7A33', mint: '#2AF598', err: '#FF4D4F'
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

// 深石墨暗底（适合⑤深色状态色 / ⑨暗金总图 / ⑩蓝图纸；可选 accent 为底部微弱主题氛围光）
function darkStage(bg = '#0E1014', gridCol = 'rgba(255,255,255,.045)', accent = '') {
  root.innerHTML = '';
  root.style.background = bg;
  div(root, {
    inset: 0,
    backgroundImage: `linear-gradient(${gridCol} 1px, transparent 1px), linear-gradient(90deg, ${gridCol} 1px, transparent 1px)`,
    backgroundSize: '48px 48px'
  });
  div(root, { inset: 0, background: 'radial-gradient(100% 55% at 50% 24%, rgba(255,255,255,.06) 0%, rgba(0,0,0,.38) 100%)' });
  if (accent) {
    div(root, { inset: 0, background: `radial-gradient(90% 42% at 50% 82%, ${accent}22 0%, transparent 72%)` });
  }
}

// 语义微辉光辅助（暗底原理画面中强化橙/绿双色可读性）
const glowBox = (col, r = 24) => `0 0 ${r}px ${col}55, inset 0 0 ${Math.round(r * 0.55)}px ${col}26`;
const glowText = (col, r = 18) => `0 0 ${r}px ${col}88`;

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

// ============================================================================
// 进阶视觉动效组件（纯 CSS/SVG 确定性纯函数，1080x1920 竖屏安全区 y:200~1480）
// ============================================================================

// 1. 背景巨幅低透明度强调字（在实拍或主画面背后弹出关键词，强化转折层次）
function bgWord(t, t0, text, o = {}) {
  if (t < t0) return null;
  const p = eo(pg(t, t0, o.d || 0.28));
  const op = (o.op === undefined ? 0.22 : o.op) * p;
  return div(root, {
    left: '0px', right: '0px', top: (o.y === undefined ? 520 : o.y) + 'px',
    textAlign: 'center', font: `900 ${o.fs || 340}px/1.0 ${o.ff || ZH}`,
    color: o.col || '#FFFFFF', opacity: op, letterSpacing: (o.ls === undefined ? 48 : o.ls) + 'px',
    transform: `scale(${lerp(1.18, 1.0, p)})`, zIndex: o.z || 2, pointerEvents: 'none', whiteSpace: 'nowrap'
  }, text);
}

// 2. 3D 玻璃卡片 Z 轴光束穿透（适用：跨学科融合 / 多技术串联 / 产业链穿透）
// layers: [{ tag:'科学领域', title:'解析数论', sub:'ζ(s) 临界带' }, ...]（建议 3~6 层）
function glassStack3D(t, t0, layers, o = {}) {
  const col = o.col || C.amber;
  const totalD = o.d || 3.2;
  const p = pg(t, t0, totalD);
  const pTilt = eio(cl((p - 0.32) / 0.36));      // 0.32~0.68：从平面交叠转向 3D 等距纵深
  const pBeam = eo(cl((p - 0.56) / 0.44));       // 0.56~1.00：立体光束贯穿所有层
  const n = Math.max(1, layers.length);

  const stage = div(root, {
    left: '0px', top: (o.top || 210) + 'px', width: W + 'px', height: (o.h || 1240) + 'px',
    perspective: '1500px', overflow: 'visible', zIndex: o.z || 8
  });

  const rx = lerp(0, o.rx === undefined ? 48 : o.rx, pTilt);
  const rz = lerp(0, o.rz === undefined ? -14 : o.rz, pTilt);
  const world = div(stage, {
    left: '50%', top: '50%', width: '0px', height: '0px',
    transformStyle: 'preserve-3d',
    transform: `translate3d(0, ${lerp(0, 10, pTilt)}px, 0) rotateX(${rx}deg) rotateZ(${rz}deg)`
  });

  const cw = o.cw || 780, ch = o.ch || 250;
  const gapZ = o.gapZ || Math.min(240, Math.round(720 / Math.max(1, n - 1)));
  const coreLabel = o.coreLabel || '共有区域';

  layers.forEach((L, idx) => {
    const enterP = eo(pg(t, t0 + idx * 0.14, 0.38));
    if (enterP <= 0) return;
    const hitThreshold = (idx + 0.25) / n;
    const lit = pBeam >= hitThreshold ? eo(cl((pBeam - hitThreshold) * n * 1.4)) : 0;

    // 平面阶段略微错位形成重叠交集，3D 阶段沿 Z 轴整齐拉开纵深（每层底部留足文字展示区）
    const flatX = (idx - (n - 1) / 2) * 34;
    const flatY = (idx - (n - 1) / 2) * 56;
    const zPos = lerp(idx * 4, ((n - 1) / 2 - idx) * gapZ, pTilt);
    const xPos = lerp(flatX, 0, pTilt);
    const yPos = lerp(flatY, 0, pTilt);
    const lCol = L.col || col;
    const borderCol = lit > 0.05 ? lCol : 'rgba(255,255,255,.28)';

    const card = div(world, {
      left: (-cw / 2) + 'px', top: (-ch / 2) + 'px', width: cw + 'px', height: ch + 'px',
      borderRadius: '20px',
      border: `${lit > 0.05 ? 3 : 2}px ${pTilt > 0.15 ? 'solid' : 'dashed'} ${borderCol}`,
      background: `linear-gradient(135deg, rgba(22,25,32,${lerp(0.86, 0.68, pTilt)}) 0%, rgba(14,16,20,${lerp(0.9, 0.58, pTilt)}) 100%)`,
      boxShadow: lit > 0.05 ? glowBox(lCol, 28) : '0 18px 46px rgba(0,0,0,.42)',
      opacity: enterP,
      transformStyle: 'preserve-3d',
      transform: `translate3d(${xPos}px, ${yPos}px, ${zPos}px) scale(${lerp(0.92, 1, enterP)})`,
      padding: '22px 34px'
    });

    if (L.tag) {
      div(card, { left: '300px', bottom: L.sub ? '128px' : '102px', font: `700 22px ${ZH}`, color: lit > 0.05 ? lCol : '#8A93A2', letterSpacing: '3px' }, L.tag);
    }
    div(card, {
      right: '36px', bottom: L.sub ? '62px' : '32px', textAlign: 'right',
      font: `900 ${o.titleFs || 54}px/1.1 ${ZH}`, color: lit > 0.05 ? '#FFFFFF' : '#E2E6ED',
      textShadow: lit > 0.05 ? glowText(lCol, 20) : 'none'
    }, L.title);
    if (L.sub) {
      div(card, { right: '36px', bottom: '20px', textAlign: 'right', font: `600 26px ${EN},${ZH}`, color: '#A5AEBE' }, L.sub);
    }

    // 每层左侧交集窗口（光束穿过时点亮）
    const winOp = cl(pTilt * 1.4) * (0.3 + 0.7 * lit);
    div(card, {
      left: '40px', top: '52px', width: '216px', height: '146px', borderRadius: '10px',
      border: `2px solid ${lCol}`,
      background: lit > 0.05 ? `${lCol}3A` : `${lCol}14`,
      boxShadow: lit > 0.05 ? glowBox(lCol, 22) : 'none',
      opacity: winOp
    });
  });

  // 平面交集徽标（阶段 1 末期亮起）或 3D 穿透光柱（阶段 2 贯通所有层）
  const coreOp = eo(cl((p - 0.18) / 0.16));
  if (coreOp > 0) {
    const beamH = lerp(146, gapZ * (n - 1) + 40, pTilt) * Math.max(0.15, pTilt < 0.1 ? 1 : pBeam);
    const topZ = lerp(n * 4 + 8, ((n - 1) / 2) * gapZ + 14, pTilt);
    div(world, {
      left: (-cw / 2 + 40) + 'px', top: (-ch / 2 + 52) + 'px', width: '216px', height: '146px',
      borderRadius: '10px', background: col, opacity: coreOp * 0.94,
      boxShadow: glowBox(col, 34),
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      font: `900 32px ${ZH}`, color: '#111317', letterSpacing: '2px',
      transform: `translate3d(0, 0, ${topZ}px)`
    }, coreLabel);

    if (pBeam > 0.02 && pTilt > 0.25) {
      div(world, {
        left: (-cw / 2 + 40) + 'px', top: (-ch / 2 + 125) + 'px', width: '216px', height: beamH + 'px',
        transformOrigin: '50% 0%',
        transform: `translate3d(0, 0, ${topZ}px) rotateX(-90deg)`,
        background: `linear-gradient(180deg, ${col}D8 0%, ${col}55 75%, ${col}08 100%)`,
        boxShadow: `0 0 40px ${col}77`,
        opacity: pBeam * 0.84
      });
    }
  }
  return stage;
}

// 3. 桌台证据叠落（浅灰工作台 + 左侧编号页签 + 真网页/论文截图带投影逐张叠落）
// items: [{ src:'img/web_a.png', t0:0.4, rot:-2, x:96, y:230, w:910, h:1040, label:'科技日报 · 2025-07' }, ...]
function evidenceDrop(t, items, o = {}) {
  if (o.desk !== false) {
    root.innerHTML = '';
    root.style.background = o.bg || '#DCDFE4';
    div(root, {
      inset: 0,
      backgroundImage: 'linear-gradient(rgba(28,31,36,.055) 1px, transparent 1px), linear-gradient(90deg, rgba(28,31,36,.055) 1px, transparent 1px)',
      backgroundSize: '36px 36px'
    });
    div(root, { inset: 0, background: 'radial-gradient(120% 70% at 50% 15%, rgba(255,255,255,.55) 0%, rgba(0,0,0,.08) 100%)' });
  }
  if (o.tab) {
    div(root, {
      left: '0px', top: (o.tabY || 240) + 'px', width: '64px', padding: '22px 0',
      background: '#C5C9D1', borderRadius: '0 14px 14px 0', boxShadow: '4px 8px 20px rgba(0,0,0,.12)',
      textAlign: 'center', font: `900 30px ${EN},${ZH}`, color: '#39404A', zIndex: 4
    }, o.tab);
  }

  let latestIdx = -1;
  items.forEach((it, idx) => { if (t >= it.t0) latestIdx = idx; });

  items.forEach((it, idx) => {
    if (t < it.t0) return;
    const p = eo(pg(t, it.t0, it.d || 0.34));
    const isOld = idx < latestIdx;
    const w = it.w || 900, h = it.h || 1060;
    const x = it.x === undefined ? (W - w) / 2 + 18 : it.x;
    const y = it.y === undefined ? 230 + idx * 34 : it.y;
    const rot = it.rot === undefined ? (idx % 2 === 0 ? -1.8 : 1.5) : it.rot;

    const card = div(root, {
      left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px',
      borderRadius: (it.r || 12) + 'px', overflow: 'hidden', background: '#FFFFFF',
      boxShadow: isOld ? '0 14px 36px rgba(0,0,0,.18)' : '0 34px 84px rgba(0,0,0,.32)',
      opacity: p,
      transform: `translateY(${lerp(-70, 0, p)}px) rotate(${lerp(rot * 1.8, rot, p)}deg) scale(${lerp(1.1, isOld ? 0.985 : 1, p)})`,
      filter: isOld ? 'brightness(.93)' : 'none',
      zIndex: (o.z || 6) + idx
    });
    img(card, it.src, {
      left: (it.ix || 0) + 'px', top: (it.iy || 0) + 'px',
      width: (it.iw || w) + 'px'
    });
    if (it.label) {
      div(card, {
        right: '20px', bottom: '20px', padding: '7px 16px', borderRadius: '8px',
        background: 'rgba(20,23,28,.86)', font: `700 24px ${ZH}`, color: '#FFFFFF', zIndex: 5
      }, it.label);
    }
  });
}

// 4. 3D 透视公式/逻辑逐级校验阶梯（无小人、硬核极简版：待审橙 → 通过绿 / 报错红闪微震 → 修正绿）
// steps: [{ text:'1 + 1', tPass:1.2 }, { text:'= succ (1 + 1)', tErr:2.4, fix:'= succ (1 + 0)', tFix:3.6 }, ...]
function stepVerify(t, steps, o = {}) {
  const colWait = o.colWait || C.amber;
  const colPass = o.colPass || C.mint;
  const colErr = o.colErr || C.err;
  const topY = o.top || 270;
  const stepH = o.stepH || Math.min(185, Math.floor(1100 / Math.max(1, steps.length)));

  const wrap = div(root, {
    left: '0px', top: topY + 'px', width: W + 'px', height: (stepH * steps.length + 120) + 'px',
    perspective: '1200px', zIndex: o.z || 10
  });

  steps.forEach((st, idx) => {
    const tIn = st.tIn === undefined ? (o.t0 || 0) + idx * 0.12 : st.tIn;
    const pIn = eo(pg(t, tIn, 0.3));
    if (pIn <= 0) return;

    const isFixed = st.tFix !== undefined && t >= st.tFix;
    const isErr = !isFixed && st.tErr !== undefined && t >= st.tErr;
    const isPass = isFixed || (st.tPass !== undefined && t >= st.tPass);

    const col = isErr ? colErr : (isPass ? colPass : colWait);
    const badge = isErr ? (st.errLabel || '报错 ✗') : (isPass ? (st.passLabel || '通过 ✓') : (st.waitLabel || '待验'));
    const text = (isFixed && st.fix) ? st.fix : st.text;
    const shake = isErr ? Math.sin((t - st.tErr) * 55) * 14 * Math.exp(-(t - st.tErr) * 4.5) : 0;

    // 阶梯错位递增，形成纵深推进感
    const x = 64 + idx * 24;
    const w = W - 128 - idx * 24;
    const y = idx * stepH;
    const box = div(wrap, {
      left: x + 'px', top: y + 'px', width: w + 'px', height: (stepH - 26) + 'px',
      borderRadius: '14px',
      border: `3px solid ${col}`,
      background: isErr ? `${colErr}22` : (isPass ? `${colPass}18` : 'rgba(20,24,32,.86)'),
      boxShadow: glowBox(col, isErr ? 32 : 22),
      opacity: pIn,
      transform: `translate3d(${shake}px, ${lerp(36, 0, pIn)}px, 0) rotateX(10deg)`,
      display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0 32px'
    });

    const leftGrp = div(box, { position: 'static', display: 'flex', alignItems: 'center', gap: '20px' });
    div(leftGrp, {
      position: 'static', minWidth: '48px', height: '48px', borderRadius: '10px',
      background: `${col}2A`, border: `2px solid ${col}`, color: col,
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      font: `900 26px ${EN}`
    }, String(idx + 1).padStart(2, '0'));
    div(leftGrp, {
      position: 'static', font: `800 ${o.fs || 40}px/1.2 ${EN},${ZH}`,
      color: isErr ? '#FFD4D4' : '#FFFFFF', textShadow: glowText(col, 14)
    }, text);

    div(box, {
      position: 'static', padding: '8px 18px', borderRadius: '999px',
      background: `${col}2E`, border: `2px solid ${col}`,
      font: `800 26px ${ZH}`, color: col, whiteSpace: 'nowrap'
    }, badge);
  });
  return wrap;
}

// 5. 极简图标算术等式（适合 2~3 秒辟谣 / 拆账 / 反差收束，如 25万页 = 4页说明 + 1700万行代码）
// lhs: { num:'25万页', label:'代码展开估算', icon:'doc', col:C.amber }
// rhsItems: [{ num:'4页', label:'正式数学说明', icon:'doc', col:C.ink }, { num:'1700万行', label:'Lean 代码', icon:'code', col:C.mint }]
function iconEquation(t, t0, lhs, rhsItems, o = {}) {
  const dark = Boolean(o.dark);
  const ink = dark ? '#F3F5F8' : C.ink;
  const sub = dark ? '#9AA3B2' : C.sub;
  const cardBg = dark ? 'rgba(24,28,36,.88)' : '#FFFFFF';
  const opSym = o.op || '=';
  const joinSym = o.join || '+';

  const ICONS = {
    doc: c => `<svg width="64" height="76" viewBox="0 0 64 76"><path d="M8 4h34l14 14v54H8z" fill="${c}" opacity=".92"/><path d="M42 4v14h14z" fill="#fff" opacity=".45"/><rect x="16" y="30" width="32" height="5" rx="2" fill="#fff" opacity=".85"/><rect x="16" y="42" width="24" height="5" rx="2" fill="#fff" opacity=".7"/></svg>`,
    code: c => `<svg width="72" height="72" viewBox="0 0 72 72"><rect x="4" y="8" width="64" height="56" rx="10" fill="${c}" opacity=".92"/><path d="M26 26l-10 10 10 10M46 26l10 10-10 10M39 22l-6 28" stroke="#fff" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    chip: c => `<svg width="72" height="72" viewBox="0 0 72 72"><rect x="16" y="16" width="40" height="40" rx="8" fill="${c}" opacity=".92"/><rect x="26" y="26" width="20" height="20" rx="3" fill="#fff" opacity=".75"/><path d="M26 6v10M36 6v10M46 6v10M26 56v10M36 56v10M46 56v10M6 26h10M6 36h10M6 46h10M56 26h10M56 36h10M56 46h10" stroke="${c}" stroke-width="4" stroke-linecap="round"/></svg>`,
    coin: c => `<svg width="72" height="72" viewBox="0 0 72 72"><circle cx="36" cy="36" r="30" fill="${c}" opacity=".92"/><text x="36" y="46" text-anchor="middle" font-size="34" font-weight="900" fill="#fff" font-family="sans-serif">$</text></svg>`
  };

  const renderNode = (parent, item, delay, big) => {
    const p = eo(pg(t, t0 + delay, 0.3));
    if (p <= 0) return;
    const ic = item.col || C.ink;
    const box = div(parent, {
      position: 'static', flex: big ? 'none' : '1',
      width: big ? '680px' : 'auto', minHeight: big ? '260px' : '300px',
      borderRadius: '22px', background: cardBg,
      border: `3px solid ${dark ? ic + '88' : 'rgba(28,31,36,.1)'}`,
      boxShadow: dark ? glowBox(ic, 20) : '0 20px 54px rgba(0,0,0,.1)',
      display: 'flex', flexDirection: big ? 'row' : 'column',
      alignItems: 'center', justifyContent: 'center', gap: big ? '34px' : '18px',
      padding: '30px 36px', opacity: p, transform: `scale(${lerp(0.88, 1, p)})`
    });
    const svgFn = ICONS[item.icon] || ICONS.doc;
    div(box, { position: 'static', lineHeight: 0 }, svgFn(ic));
    const meta = div(box, { position: 'static', textAlign: big ? 'left' : 'center' });
    div(meta, { position: 'static', font: `900 ${big ? 76 : 62}px/1.1 ${EN},${ZH}`, color: ic }, item.num);
    div(meta, { position: 'static', marginTop: '10px', font: `700 30px ${ZH}`, color: sub }, item.label);
  };

  const container = div(root, {
    left: '64px', right: '64px', top: (o.top || 340) + 'px',
    display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '34px', zIndex: o.z || 10
  });

  renderNode(container, lhs, 0, true);

  const pOp = eo(pg(t, t0 + 0.35, 0.22));
  if (pOp > 0) {
    div(container, {
      position: 'static', font: `900 84px/1 ${EN}`, color: ink,
      opacity: pOp, transform: `scale(${lerp(1.4, 1, pOp)})`
    }, opSym);
  }

  const row = div(container, {
    position: 'static', width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '20px'
  });
  rhsItems.forEach((it, idx) => {
    if (idx > 0) {
      const pJ = eo(pg(t, t0 + 0.5 + idx * 0.25, 0.2));
      div(row, { position: 'static', font: `900 68px/1 ${EN}`, color: ink, opacity: pJ }, joinSym);
    }
    renderNode(row, it, 0.48 + idx * 0.26, false);
  });
  return container;
}

// 6. 风格⑫「原声切片轻浮层」专用组件（实拍护底、说话人名牌、磨砂胶囊、渐变带、对比条与半圆指针仪表盘）
function topShade(h = 420, op = 0.70) {
  return div(root, {
    left: 0, top: 0, width: W + 'px', height: h + 'px',
    background: `linear-gradient(180deg, rgba(12,14,19,${op}) 0%, rgba(12,14,19,0) 100%)`,
    zIndex: 4, pointerEvents: 'none'
  });
}
function speakerBadge(x, y, name, role, col = C.cy) {
  const box = div(root, {
    left: x + 'px', top: y + 'px',
    padding: '14px 24px 14px 20px', borderRadius: '14px',
    background: 'rgba(14,16,22,.82)', border: '1px solid rgba(255,255,255,.14)',
    borderLeft: `7px solid ${col}`, boxShadow: '0 14px 36px rgba(0,0,0,.38)', zIndex: 22
  });
  div(box, { position: 'static', font: `900 34px/1.15 ${EN},${ZH}`, color: '#FFFFFF' }, name);
  div(box, { position: 'static', marginTop: '4px', font: `700 22px/1.2 ${ZH}`, color: col }, role);
  return box;
}
function pill(x, y, text, col = C.cy, o = {}) {
  return div(root, {
    left: x + 'px', top: y + 'px',
    padding: o.pad || '9px 20px', borderRadius: '999px',
    background: o.bg || (o.dark ? 'rgba(14,16,22,.84)' : col),
    border: o.border || (o.dark ? `2px solid ${col}` : 'none'),
    font: `800 ${o.fs || 24}px/1.15 ${ZH}`,
    color: o.tc || (o.dark ? col : '#FFFFFF'),
    letterSpacing: '0.5px', boxShadow: o.sh || 'none',
    zIndex: o.z || 22, whiteSpace: 'nowrap'
  }, text);
}
function fadeBand(t, t0, t1, fi = 0.26, fo = 0.28) {
  if (t < t0 || t > t1) return 0;
  const inP = eo(pg(t, t0, fi));
  const outP = t > t1 - fo ? cl((t1 - t) / fo) : 1;
  return inP * outP;
}
function addPillFade(x, y, text, col, op, dy, o = {}) {
  if (op <= 0.01) return null;
  const e = pill(x, y, text, col, o);
  e.style.opacity = Number(op).toFixed(3);
  e.style.transform = `translateY(${Number(dy || 0).toFixed(1)}px)`;
  return e;
}
// 超薄两行速度/比例对照条（无冗余卡片标题，适配实拍下部胸口安全区 y≈1170）
function compareBars(x, y, rows, o = {}) {
  const op = o.op === undefined ? 1 : o.op;
  if (op <= 0.01) return null;
  const panel = div(root, {
    left: x + 'px', top: y + 'px', width: (o.w || 968) + 'px', padding: '22px 28px',
    borderRadius: '20px', background: 'rgba(14,16,22,.84)',
    border: `1.5px solid ${o.borderCol || 'rgba(255,255,255,.16)'}`,
    boxShadow: '0 20px 54px rgba(0,0,0,.48)',
    display: 'flex', flexDirection: 'column', gap: '18px',
    opacity: Number(op).toFixed(3),
    transform: `translateY(${Number(o.dy || 0).toFixed(1)}px)`, zIndex: o.z || 18
  });
  rows.forEach(r => {
    const row = div(panel, { position: 'static', display: 'flex', alignItems: 'center', gap: '20px' });
    div(row, { position: 'static', width: (o.labelW || 132) + 'px', font: `800 30px/1.1 ${ZH}`, color: '#F2F5F8', flexShrink: 0 }, r.label);
    const track = div(row, {
      position: 'relative', flex: '1 1 auto', height: '20px', borderRadius: '999px',
      background: 'rgba(255,255,255,.12)', overflow: 'hidden'
    });
    div(track, {
      left: 0, top: 0, width: r.w, height: '100%', borderRadius: '999px',
      background: r.barCol || C.or, boxShadow: r.glow || 'none'
    });
    div(row, {
      position: 'static', width: (o.valW || 142) + 'px', textAlign: 'right',
      font: `900 32px/1 ${EN}`, color: r.textCol || '#FFFFFF', flexShrink: 0
    }, r.pct);
  });
  return panel;
}
// 左上留白区磨砂半圆指针仪表盘（避开说话人发顶与右上角标，angDeg: -65 左红区 ~ +62 右绿区）
function semiGauge(x, y, angDeg, label, o = {}) {
  const op = o.op === undefined ? 1 : o.op;
  if (op <= 0.01) return null;
  const rad = angDeg * Math.PI / 180;
  const nx = (170 + 100 * Math.sin(rad)).toFixed(1);
  const ny = (144 - 100 * Math.cos(rad)).toFixed(1);
  const warn = Boolean(o.warn);
  const card = div(root, {
    left: x + 'px', top: y + 'px', width: (o.w || 436) + 'px', height: (o.h || 210) + 'px',
    borderRadius: '20px', background: 'rgba(14,16,22,.84)',
    border: `2px solid ${o.borderCol || (warn ? 'rgba(255,77,79,.55)' : 'rgba(255,212,59,.45)')}`,
    boxShadow: glowBox(o.glowCol || (warn ? C.err : C.amber), 18),
    display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
    paddingTop: '4px', opacity: Number(op).toFixed(3),
    transform: `translateY(${Number(o.dy || 0).toFixed(1)}px)`, zIndex: o.z || 20
  });
  div(card, { position: 'static', lineHeight: 0 }, `
    <svg width="286" height="136" viewBox="0 0 340 162">
      <path d="M 46 144 A 124 124 0 0 1 294 144" fill="none" stroke="rgba(255,255,255,.12)" stroke-width="22" stroke-linecap="round"/>
      <path d="M 46 144 A 124 124 0 0 1 99 42" fill="none" stroke="#FF4D4F" stroke-width="22" stroke-linecap="round"/>
      <path d="M 118 31 A 124 124 0 0 1 222 31" fill="none" stroke="#FFD43B" stroke-width="22" stroke-linecap="round"/>
      <path d="M 241 42 A 124 124 0 0 1 294 144" fill="none" stroke="#2AF598" stroke-width="22" stroke-linecap="round"/>
      <line x1="170" y1="144" x2="${nx}" y2="${ny}" stroke="#FFFFFF" stroke-width="8" stroke-linecap="round"/>
      <circle cx="170" cy="144" r="14" fill="#FFFFFF"/>
      <circle cx="170" cy="144" r="7" fill="${warn ? '#FF4D4F' : '#FFD43B'}"/>
    </svg>`);
  div(card, {
    position: 'static', marginTop: '2px', font: `900 32px/1.1 ${ZH}`,
    color: o.labelCol || (warn ? '#FF7A6B' : '#FFD43B'), letterSpacing: '1px'
  }, label);
  return card;
}

// 账号统一 HUD：右上角角标 + 底部细进度条 + 白字粗描边单行中文字幕
const STROKE = { webkitTextStroke: '12px #111317', paintOrder: 'stroke fill' };
function hud(progress) {
  div(root, { right: '56px', top: '84px', font: `900 32px ${ZH}`, color: C.white, ...STROKE, webkitTextStroke: '7px #111317', zIndex: 50 }, ACCOUNT_NAME);
  div(root, { left: 0, bottom: 0, height: '6px', width: (W * cl(progress)) + 'px', background: '#fff', boxShadow: '0 0 0 1px rgba(0,0,0,.25)', opacity: 0.9, zIndex: 50 });
}
function caption(html, top, fs) {
  div(root, { left: '30px', right: '30px', top: (top || 1560) + 'px', textAlign: 'center', font: `900 ${fs || 66}px/1.25 ${ZH}`, color: C.white, ...STROKE, zIndex: 40 }, html);
}
function caps(t, o = {}) {
  if (!window.TL) return;
  for (const L of TL) {
    for (let i = 0; i < L.scr.length; i++) {
      const s = L.scr[i], nx = L.scr[i + 1], end = nx ? nx.t : L.e + 0.22;
      if (t >= s.t && t < end) {
        caption(s.p.map(([x, k]) => (k && CAPC[k]) ? `<span style="color:${CAPC[k]}">${x}</span>` : x).join(''), o.top, o.fs);
        return;
      }
    }
  }
}
const OR = s => `<span style="color:${C.or}">${s}</span>`, GN = s => `<span style="color:${C.gr}">${s}</span>`, YW = s => `<span style="color:${C.yw}">${s}</span>`;
