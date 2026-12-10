// Option 3（高占比原片切片版）：约 85% 演播室实拍切片 + 极简浮层 + 仅 3 处纯图形独立切出
// 复用 kit.js 与 kf.js 中的 speakerBadge / topShade / pill 等基础组件
const D = {};

function slideUp(t, t0, d = 0.28) {
  return eo(pg(t, t0, d));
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
  e.style.opacity = op.toFixed(3);
  e.style.transform = `translateY(${dy.toFixed(1)}px)`;
  return e;
}

// ---------------------------------------------------------------------------
// 1 (0.00-8.06s): Erik 实拍全段（开场节目名 -> 9 家换后量子锁绿盾 -> 为什么偏偏是现在？）
// ---------------------------------------------------------------------------
D.s1 = t => {
  vid('s1', t, {
    z0: 1.00 + 0.007 * t + 0.06 * eo(pg(t, 5.42, 0.28)),
    push: 0
  });
  topShade(380, 0.68);

  if (t < 0.20) {
    div(root, { inset: 0, background: '#000', opacity: (1 - t / 0.20).toFixed(3), zIndex: 35, pointerEvents: 'none' });
  }

  const pSp = slideUp(t, 1.15, 0.30);
  if (pSp > 0) {
    speakerBadge(lerp(-360, 56, pSp), 1340, 'Erik Torenberg', 'a16z 合伙人 · 主持人', C.cy);
  }

  // 0.22-2.44s: 节目信息胶囊
  const op0 = fadeBand(t, 0.22, 2.44, 0.26, 0.24);
  if (op0 > 0) {
    const pIn = eo(pg(t, 0.22, 0.26));
    addPillFade(56, 132, '2026-12-06 · THE A16Z SHOW', C.cy, op0, lerp(16, 0, pIn), { dark: true, fs: 24, pad: '9px 22px', z: 20 });
  }

  // 2.44-5.45s: Option 3 KF1 磨砂绿盾徽标（9 家科技巨头 · 换后量子锁）
  const op1 = fadeBand(t, 2.44, 5.45, 0.28, 0.25);
  if (op1 > 0) {
    const pIn = eo(pg(t, 2.44, 0.28));
    const badge = div(root, {
      left: '56px', top: '132px', padding: '13px 26px', borderRadius: '999px',
      background: 'rgba(14,16,22,.84)', border: '2px solid rgba(42,245,152,.55)',
      boxShadow: glowBox(C.mint, 16), display: 'flex', alignItems: 'center', gap: '14px',
      opacity: op1.toFixed(3), transform: `translateY(${lerp(18, 0, pIn).toFixed(1)}px)`, zIndex: 20
    });
    div(badge, { position: 'static', lineHeight: 0 }, `
      <svg width="30" height="34" viewBox="0 0 36 40">
        <path d="M18 2L34 9v13c0 10-7 16-16 18C9 38 2 32 2 22V9z" fill="${C.mint}"/>
        <path d="M11 20l5 5 10-10" fill="none" stroke="#0E1014" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`);
    div(badge, {
      position: 'static', font: `800 30px/1 ${ZH},${EN}`, color: '#F3FAF6', letterSpacing: '0.5px'
    }, `<span style="color:${C.mint};font-family:${EN};font-weight:900">9 家</span>科技巨头 · 换后量子锁`);
  }

  // 5.55-8.06s: 提问发问大字（完全避开 Erik 卷发与右上角标）
  if (t >= 5.55) {
    bigT(t, 5.55, 56, 168, `为什么偏偏是现在<span style="color:${C.yw}">？</span>`, { fs: 76, col: '#FFFFFF', st: 12, z: 16 });
  }
};

// ---------------------------------------------------------------------------
// 2a (8.06-17.40s): Sam 首次登场连续实拍（25万页 AI 数学证明浮层）
// ---------------------------------------------------------------------------
D.s2a = t => {
  vid('s2a', t, {
    z0: 1.00 + 0.006 * (t - 8.06) + 0.05 * eo(pg(t, 14.80, 0.30)),
    push: 0
  });
  topShade(380, 0.64);

  const pSp = slideUp(t, 8.15, 0.30);
  if (pSp > 0) {
    speakerBadge(lerp(-360, 56, pSp), 1340, 'Sam Altman', 'OpenAI CEO', C.or);
  }

  const opStat = fadeBand(t, 9.50, 15.00, 0.30, 0.40);
  if (opStat > 0) {
    const pIn = eo(pg(t, 9.50, 0.30));
    const wrap = div(root, {
      left: '56px', top: '132px', opacity: opStat.toFixed(3),
      transform: `translateY(${lerp(-18, 0, pIn).toFixed(1)}px)`, zIndex: 18
    });
    div(wrap, {
      position: 'static', font: `900 112px/0.95 ${EN},${ZH}`, color: C.or,
      webkitTextStroke: '12px #111317', paintOrder: 'stroke fill'
    }, '25万页');
    div(wrap, {
      position: 'static', marginTop: '14px', font: `900 36px/1.15 ${ZH}`, color: '#FFFFFF',
      webkitTextStroke: '8px #111317', paintOrder: 'stroke fill'
    }, 'AI 数学证明');
  }
};

// ---------------------------------------------------------------------------
// 2b (17.40-21.88s): 独立图卡 1/3 —— 暗底裂纹锁 SVG + “测出加密弱点” + 绿盾澄清
// ---------------------------------------------------------------------------
D.s2b = t => {
  const a = 17.40, dur = 21.88 - a, pAll = cl((t - a) / dur);
  darkStage('#0E1014', 'rgba(255,255,255,.045)', C.amber);

  // 持续暖光扫过暗底，避免静态闷帧
  div(root, {
    left: Math.round(lerp(-260, 580, pAll)) + 'px', top: '260px', width: '760px', height: '940px',
    background: 'radial-gradient(closest-side, rgba(255,107,53,.16), rgba(42,245,152,.07) 58%, transparent 100%)',
    pointerEvents: 'none', zIndex: 3
  });

  const stageWrap = div(root, {
    left: 0, top: 0, width: W + 'px', height: H + 'px',
    transform: `scale(${lerp(0.95, 1.06, pAll).toFixed(4)}) translateY(${lerp(18, -14, pAll).toFixed(1)}px)`,
    transformOrigin: '50% 44%', zIndex: 10, pointerEvents: 'none'
  });

  const pLock = eo(pg(t, a, 0.34));
  const split = eo(pg(t, 18.65, 0.45));
  const pCrack = eo(pg(t, 18.65, 0.45));
  const shakeX = t >= 18.65 && t < 19.25 ? Math.sin((t - 18.65) * 42) * 8 * Math.exp(-(t - 18.65) * 6.5) : 0;
  const vibX = t < 18.65 ? Math.sin((t - a) * 28) * 3.5 * cl((t - a) / 0.8) : 0;

  div(stageWrap, {
    left: '340px', top: '356px', width: '400px', height: '400px',
    borderRadius: '50%',
    background: `radial-gradient(circle, rgba(255,107,53,${(0.14 + 0.10 * split + 0.04 * Math.sin(pAll * 12)).toFixed(3)}) 0%, rgba(255,107,53,0) 70%)`,
    zIndex: 6
  });

  const lx = (-8 * split).toFixed(2), ly = (2 * split).toFixed(2), lr = (-2.5 * split).toFixed(2);
  const rx = (8 * split).toFixed(2), ry = (-2 * split).toFixed(2), rr = (2.5 * split).toFixed(2);
  const dashOff = Math.round(280 * (1 - pCrack));

  div(stageWrap, {
    left: Math.round(404 + shakeX + vibX) + 'px', top: '388px', lineHeight: 0, zIndex: 12,
    opacity: pLock.toFixed(3), transform: `scale(${lerp(0.86, 1.0, pLock).toFixed(4)})`
  }, `
    <svg width="272" height="272" viewBox="0 0 480 480">
      <g transform="translate(${lx}, ${ly}) rotate(${lr} 240 280)">
        <path d="M168 184V138a72 72 0 0 1 68-72v26a46 46 0 0 0-42 46v46z" fill="#FF7A33"/>
        <path d="M126 184h110l-22 66 28 54-30 92H126a26 26 0 0 1-26-26V210a26 26 0 0 1 26-26z" fill="#FF6B35"/>
      </g>
      <g transform="translate(${rx}, ${ry}) rotate(${rr} 240 280)">
        <path d="M244 66a72 72 0 0 1 68 72v46h-26v-46a46 46 0 0 0-42-46z" fill="#FF9870"/>
        <path d="M250 184h104a26 26 0 0 1 26 26v160a26 26 0 0 1-26 26H226l30-92-28-54z" fill="#E85623"/>
      </g>
      <path d="M246 172L218 250L254 304L216 408" fill="none" stroke="#FFE5D6" stroke-width="10" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="280" stroke-dashoffset="${dashOff}"/>
    </svg>`);

  const pT = slideUp(t, 19.10, 0.28);
  if (pT > 0) {
    div(stageWrap, {
      left: '0px', top: '720px', width: W + 'px', textAlign: 'center',
      font: `900 86px/1.12 ${ZH}`, color: '#FFFFFF', letterSpacing: '2px',
      opacity: pT.toFixed(3), transform: `scale(${lerp(1.12, 1.0, pT).toFixed(4)})`, zIndex: 12
    }, '测出加密弱点');
  }

  const pOk = slideUp(t, 19.90, 0.30);
  if (pOk > 0) {
    const okPill = div(stageWrap, {
      left: '278px', top: '908px', width: '524px', padding: '18px 28px',
      borderRadius: '999px', background: 'rgba(16,163,127,.16)',
      border: `2px solid ${C.mint}`, boxShadow: glowBox(C.mint, Math.round(16 + 8 * Math.sin(pAll * 14))),
      display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '16px',
      opacity: pOk.toFixed(3), transform: `translateY(${lerp(24, 0, pOk).toFixed(1)}px)`, zIndex: 14
    });
    div(okPill, { position: 'static', lineHeight: 0 }, `
      <svg width="36" height="40" viewBox="0 0 36 40">
        <path d="M18 2L34 9v13c0 10-7 16-16 18C9 38 2 32 2 22V9z" fill="${C.mint}"/>
        <path d="M11 20l5 5 10-10" fill="none" stroke="#0E1014" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`);
    div(okPill, { position: 'static', font: `800 34px ${ZH}`, color: '#D2FCE9' }, '新标准不受影响');
  }
};

// ---------------------------------------------------------------------------
// 3a (21.88-29.97s): Ben Horowitz 实拍（现有加密前提 / 只是还没破？）
// ---------------------------------------------------------------------------
D.s3a = t => {
  vid('s3a', t, {
    z0: 1.00 + 0.007 * (t - 21.88),
    push: 0
  });
  topShade(400, 0.72);

  const pSp = slideUp(t, 22.00, 0.28);
  if (pSp > 0) {
    speakerBadge(lerp(-360, 56, pSp), 1340, 'Ben Horowitz', 'a16z 联创', C.cy);
  }

  const pPill = slideUp(t, 23.50, 0.28);
  if (pPill > 0) {
    addPillFade(56, 118, '现有加密前提', C.cy, pPill, lerp(14, 0, pPill), { dark: true, fs: 24, pad: '8px 22px', z: 20 });
  }
  if (t >= 25.00) {
    bigT(t, 25.00, 56, 182, '只是还没破？', { fs: 76, col: '#FFFFFF', st: 12, z: 16 });
  }
};

// ---------------------------------------------------------------------------
// 3b (29.97-38.54s): Ben 实拍推近 + 下部超薄两行进度条（旧锁破防 vs 新锁换装）+ 麻烦就大了
// ---------------------------------------------------------------------------
D.s3b = t => {
  vid('s3b', t, {
    z0: 1.09 + 0.006 * (t - 29.97),
    push: 0
  });
  topShade(340, 0.56);
  div(root, {
    left: 0, bottom: 0, width: W + 'px', height: '760px',
    background: 'linear-gradient(180deg, rgba(10,12,16,0) 0%, rgba(10,12,16,.74) 100%)', zIndex: 10
  });

  // 30.15-36.40s: Option 3 KF4 超薄两行速度对比条（无额外卡片表头）
  const opPanel = fadeBand(t, 30.15, 36.40, 0.30, 0.35);
  if (opPanel > 0) {
    const pIn = eo(pg(t, 30.15, 0.30));
    const kCrack = eo(pg(t, 30.40, 2.80));
    const kMig = eo(pg(t, 30.80, 4.20));
    const hit = t >= 33.20 && t < 33.90 ? Math.sin((t - 33.20) * 34) * 7 * Math.exp(-(t - 33.20) * 4.5) : 0;

    const pct1 = Math.round(100 * kCrack);
    const pct2 = Math.round(38 * kMig);

    const panel = div(root, {
      left: (56 + hit).toFixed(1) + 'px', top: '1170px', width: '968px', padding: '22px 28px',
      borderRadius: '20px', background: 'rgba(14,16,22,.84)',
      border: `1.5px solid ${t >= 33.20 ? 'rgba(255,107,53,.62)' : 'rgba(255,255,255,.16)'}`,
      boxShadow: '0 20px 54px rgba(0,0,0,.48)',
      display: 'flex', flexDirection: 'column', gap: '18px',
      opacity: opPanel.toFixed(3), transform: `translateY(${lerp(24, 0, pIn).toFixed(1)}px)`, zIndex: 18
    });

    const rows = [
      { label: '旧锁破防', pct: pct1 >= 100 ? '100% ⚠' : `${pct1}%`, w: `${pct1}%`, barCol: C.or, textCol: '#FF9870', glow: glowBox(C.or, 14) },
      { label: '新锁换装', pct: `${pct2}%`, w: `${pct2}%`, barCol: C.mint, textCol: '#9DF7CC', glow: glowBox(C.mint, 12) }
    ];
    rows.forEach(r => {
      const row = div(panel, { position: 'static', display: 'flex', alignItems: 'center', gap: '20px' });
      div(row, { position: 'static', width: '132px', font: `800 30px/1.1 ${ZH}`, color: '#F2F5F8', flexShrink: 0 }, r.label);
      const track = div(row, {
        position: 'relative', flex: '1 1 auto', height: '20px', borderRadius: '999px',
        background: 'rgba(255,255,255,.12)', overflow: 'hidden'
      });
      div(track, {
        left: 0, top: 0, width: r.w, height: '100%', borderRadius: '999px',
        background: r.barCol, boxShadow: r.glow
      });
      div(row, {
        position: 'static', width: '142px', textAlign: 'right',
        font: `900 32px/1 ${EN}`, color: r.textCol, flexShrink: 0
      }, r.pct);
    });
  }

  const pSp = slideUp(t, 37.35, 0.26);
  if (pSp > 0) {
    speakerBadge(lerp(-360, 56, pSp), 1340, 'Ben Horowitz', 'a16z 联创', C.cy);
  }
  if (t >= 37.45) {
    bigT(t, 37.45, 56, 182, '麻烦就大了', { fs: 92, col: C.or, st: 12, z: 16 });
  }
};

// ---------------------------------------------------------------------------
// 4a (38.54-42.30s): Sam 实拍提出“时间压缩”
// ---------------------------------------------------------------------------
D.s4a = t => {
  vid('s4a', t, {
    z0: 1.00 + 0.014 * (t - 38.54),
    push: 0
  });
  topShade(380, 0.66);

  const pTag = slideUp(t, 38.70, 0.26);
  if (pTag > 0) {
    addPillFade(56, 126, 'TIME COMPRESSION', C.or, pTag, lerp(14, 0, pTag), { dark: true, fs: 24, pad: '8px 22px', z: 20 });
  }
  if (t >= 39.80) {
    bigT(t, 39.80, 56, 192, '时间压缩', { fs: 86, col: '#FFFFFF', st: 13, z: 16 });
  }
  speakerBadge(56, 1340, 'Sam Altman', 'OpenAI CEO', C.or);
};

// ---------------------------------------------------------------------------
// 4b (42.30-47.88s): 独立图卡 2/3 —— 纯暗底双速剪刀差曲线（同 KF5 干净极简设计）
// ---------------------------------------------------------------------------
D.s4b = t => {
  const a = 42.30, dur = 47.88 - a;
  const pAll = cl((t - a) / dur);
  const pDraw = cl((t - (a + 0.10)) / 3.90);
  const pEase = eo(pDraw);
  darkStage('#0E1014', 'rgba(255,255,255,.045)', C.or);

  div(root, {
    left: Math.round(lerp(60, 780, pAll)) + 'px', top: '340px', width: '280px', height: '900px',
    background: 'linear-gradient(90deg, transparent 0%, rgba(255,107,53,.16) 65%, transparent 100%)',
    pointerEvents: 'none', zIndex: 3
  });

  bigT(t, a + 0.04, 64, 186, '机器时间 vs 人类时间', { fs: 68, col: '#FFFFFF', st: 0, z: 12 });

  const chartBox = div(root, {
    left: 0, top: 0, width: W + 'px', height: H + 'px',
    transform: `scale(${lerp(0.95, 1.06, pAll).toFixed(4)}) translateY(${lerp(20, -16, pAll).toFixed(1)}px)`,
    transformOrigin: '52% 48%', zIndex: 8, pointerEvents: 'none'
  });

  const NS = 'http://www.w3.org/2000/svg';
  const sv = document.createElementNS(NS, 'svg');
  sv.setAttribute('width', W);
  sv.setAttribute('height', H);
  sv.style.cssText = 'position:absolute;left:0;top:0;z-index:8';
  chartBox.appendChild(sv);
  const el = (n, at = {}, par) => {
    const e = document.createElementNS(NS, n);
    for (const k in at) e.setAttribute(k, at[k]);
    (par || sv).appendChild(e);
    return e;
  };

  el('defs', {}).innerHTML = `
    <linearGradient id="gapGradOpt3" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FF6B35" stop-opacity="0.42"/>
      <stop offset="100%" stop-color="#FF6B35" stop-opacity="0.06"/>
    </linearGradient>
    <clipPath id="gapClipOpt3"><rect x="140" y="390" width="${Math.round(780 * pDraw)}" height="860"/></clipPath>
    <filter id="glowOrOpt3" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  `;

  [490, 740, 990, 1240].forEach(yy => {
    el('line', { x1: 120, y1: yy, x2: 960, y2: yy, stroke: 'rgba(255,255,255,.10)', 'stroke-width': 2, 'stroke-dasharray': yy === 1240 ? 'none' : '8 10' });
  });
  el('line', { x1: 120, y1: 390, x2: 120, y2: 1240, stroke: 'rgba(255,255,255,.22)', 'stroke-width': 2 });

  [['2024', 140, 0.0], ['2025', 400, 0.30], ['2026', 660, 0.62], ['2027', 920, 0.90]].forEach(([lbl, xx, thr]) => {
    const lit = pDraw >= thr;
    el('line', { x1: xx, y1: 1240, x2: xx, y2: 1256, stroke: lit ? C.amber : 'rgba(255,255,255,.45)', 'stroke-width': lit ? 4 : 3 });
    txt(el, xx, 1304, lbl, { c: lit ? '#FFFFFF' : '#A6B0BE', fs: 30, en: true, fw: 800 });
  });

  el('path', {
    d: 'M 140 1150 C 400 1120, 620 930, 920 430 L 920 985 L 660 1045 L 400 1100 Z',
    fill: 'url(#gapGradOpt3)', 'clip-path': 'url(#gapClipOpt3)'
  });

  const humLen = 810;
  el('path', {
    d: 'M 140 1150 L 400 1100 L 660 1045 L 920 985',
    fill: 'none', stroke: C.cy, 'stroke-width': 9, 'stroke-linecap': 'round',
    'stroke-dasharray': humLen, 'stroke-dashoffset': Math.round(humLen * (1 - pDraw))
  });

  const macLen = 1090;
  el('path', {
    d: 'M 140 1150 C 400 1120, 620 930, 920 430',
    fill: 'none', stroke: C.or, 'stroke-width': 12, 'stroke-linecap': 'round', filter: 'url(#glowOrOpt3)',
    'stroke-dasharray': macLen, 'stroke-dashoffset': Math.round(macLen * (1 - pDraw))
  });

  const curX = Math.round(lerp(140, 920, pDraw));
  el('line', { x1: curX, y1: 410, x2: curX, y2: 1240, stroke: 'rgba(255,152,112,.52)', 'stroke-width': 3, 'stroke-dasharray': '7 7' });

  if (pDraw > 0.22) {
    const labelOp = cl((pDraw - 0.22) / 0.20);
    txt(el, 320, 560, '机器时间', { c: '#FF9870', fs: 44, fw: 900, a: 'start', op: labelOp });
    txt(el, 620, 1142, '人类时间', { c: C.cy, fs: 40, fw: 800, a: 'middle', op: labelOp });
  }

  if (pEase > 0.88) {
    const pe = cl((pEase - 0.88) / 0.12);
    el('circle', { cx: 920, cy: 985, r: 11, fill: C.cy, opacity: pe });
    el('circle', { cx: 920, cy: 430, r: 24 + 5 * Math.sin(pAll * 16), fill: C.or, opacity: 0.34 * pe });
    el('circle', { cx: 920, cy: 430, r: 12, fill: '#FFD2BD', opacity: pe });
    el('line', { x1: 920, y1: 454, x2: 920, y2: 964, stroke: 'rgba(255,122,51,.7)', 'stroke-width': 3, 'stroke-dasharray': '8 8', opacity: pe });
  }

  const pGap = slideUp(t, 46.00, 0.28);
  if (pGap > 0) {
    div(chartBox, {
      left: '672px', top: '752px', padding: '10px 24px', borderRadius: '999px',
      background: 'rgba(255,107,53,.24)', border: `2px solid ${C.amber}`,
      boxShadow: glowBox(C.amber, Math.round(14 + 8 * Math.sin(pAll * 14))),
      font: `800 30px ${ZH}`, color: '#FFD7C4',
      opacity: pGap.toFixed(3), transform: `scale(${lerp(1.2, 1, pGap).toFixed(4)})`, zIndex: 14
    }, '剪刀差');
  }
};

// ---------------------------------------------------------------------------
// 4c (47.88-50.95s): 三人同框宽景（fill 模式 + 极简标题）
// ---------------------------------------------------------------------------
D.s4c = t => {
  vid('s4c', t, {
    z0: 1.00 + 0.018 * (t - 47.88),
    push: 0
  });
  topShade(420, 0.62);
  bigT(t, 48.05, 56, 192, `节奏错位 · <span style="color:${C.amber}">全方位棘手</span>`, { fs: 68, col: '#FFFFFF', st: 12, z: 16 });
};

// ---------------------------------------------------------------------------
// 5a0 (50.95-51.95s): 三人同框 1s 过渡接 Sam 开口
// ---------------------------------------------------------------------------
D.s5a0 = t => {
  vid('s5a0', t, {
    z0: 1.00 + 0.030 * (t - 50.95),
    push: 0
  });
  topShade(340, 0.56);
};

// ---------------------------------------------------------------------------
// 5a1 (51.95-58.28s): Sam 近景实拍（划一条智力上限）
// ---------------------------------------------------------------------------
D.s5a1 = t => {
  vid('s5a1', t, {
    z0: 1.00 + 0.010 * (t - 51.95),
    push: 0
  });
  topShade(380, 0.64);
  speakerBadge(56, 1340, 'Sam Altman', 'OpenAI CEO', C.or);

  const pTag = slideUp(t, 54.60, 0.26);
  if (pTag > 0) {
    addPillFade(56, 122, 'OPENAI 官方提案', C.gr, pTag, lerp(14, 0, pTag), { fs: 24, pad: '8px 20px', z: 20 });
  }
  if (t >= 54.80) {
    bigT(t, 54.80, 56, 186, '给 AI 划智力上限', { fs: 78, col: C.mint, st: 12, z: 16 });
  }
};

// ---------------------------------------------------------------------------
// 5b (58.28-64.80s): 独立图卡 3/3 —— 纯竖向“AI 智商刻度尺”（同 KF6 无底条无网页）
// ---------------------------------------------------------------------------
D.s5b = t => {
  const a = 58.28, dur = 64.80 - a, pAll = cl((t - a) / dur);
  paper();

  // 柔和微光泽移动带与持续推镜保证浅底运动充分
  div(root, {
    left: Math.round(lerp(-320, 520, pAll)) + 'px', top: '280px', width: '740px', height: '1080px',
    background: 'radial-gradient(closest-side, rgba(16,163,127,.10), rgba(255,107,53,.09) 60%, transparent 100%)',
    pointerEvents: 'none', zIndex: 3
  });

  const stageWrap = div(root, {
    left: 0, top: 0, width: W + 'px', height: H + 'px',
    transform: `scale(${lerp(0.95, 1.06, pAll).toFixed(4)}) translateY(${lerp(24, -18, pAll).toFixed(1)}px)`,
    transformOrigin: '42% 48%', zIndex: 8, pointerEvents: 'none'
  });

  const pHead = slideUp(t, a, 0.26);
  addPillFade(64, 152, '困惑度标尺', C.gr, pHead, lerp(14, 0, pHead), { fs: 24, pad: '8px 20px' });
  bigT(t, a + 0.04, 64, 218, '越往下 · 模型越聪明', { fs: 62, col: C.ink, st: 0, z: 12 });

  // 竖向测温刻度轨道
  div(stageWrap, {
    left: '214px', top: '364px', width: '40px', height: '970px',
    borderRadius: '20px', background: '#DFE3DC', zIndex: 6
  });
  const pBar = eo(pg(t, 58.40, 4.80));
  const barH = Math.round(816 * pBar);
  if (barH > 0) {
    div(stageWrap, {
      left: '214px', top: '364px', width: '40px', height: barH + 'px',
      borderRadius: '20px',
      background: `linear-gradient(180deg, ${C.cy} 0%, ${C.gr} 52%, ${C.or} 100%)`,
      boxShadow: '0 8px 28px rgba(16,163,127,.22)', zIndex: 7
    });
  }

  const marks = [
    { t0: 58.65, tNext: 60.15, y: 406, num: '0.99', label: 'GPT-3.5 对话', col: C.ink, subC: C.sub, dotC: C.cy },
    { t0: 60.15, tNext: 61.70, y: 650, num: '0.91', label: 'GPT-4 推理', col: C.ink, subC: C.sub, dotC: '#25B79C' },
    { t0: 61.70, tNext: 63.25, y: 896, num: '0.76', label: '攻克数学难题', col: C.gr, subC: '#0C513D', dotC: C.gr }
  ];
  marks.forEach(mk => {
    const pm = slideUp(t, mk.t0, 0.30);
    if (pm <= 0) return;
    const isNow = t >= mk.t0 && t < mk.tNext;
    div(stageWrap, {
      left: '220px', top: (mk.y + 12) + 'px', width: '28px', height: '28px',
      borderRadius: '50%', background: '#FFFFFF', border: `6px solid ${mk.dotC}`,
      opacity: pm.toFixed(3), transform: `scale(${isNow ? 1.2 : 1})`, zIndex: 12
    });
    div(stageWrap, {
      left: '310px', top: (mk.y - 8) + 'px', display: 'flex', alignItems: 'baseline', gap: '24px',
      opacity: pm.toFixed(3), transform: `translateX(${lerp(28, 0, pm).toFixed(1)}px) scale(${isNow ? 1.04 : 1})`,
      transformOrigin: '0% 50%', zIndex: 12
    }, `<span style="font:900 58px/1 ${EN};color:${mk.col}">${mk.num}</span><span style="font:800 34px/1.2 ${ZH};color:${mk.subC}">${mk.label}</span>`);
  });

  const pLine = eo(pg(t, 63.00, 0.55));
  if (pLine > 0) {
    div(stageWrap, {
      left: '64px', top: '1178px', width: Math.round(952 * pLine) + 'px', height: '6px',
      borderRadius: '3px', background: C.or, boxShadow: '0 0 22px rgba(255,107,53,.55)', zIndex: 11
    });
    div(stageWrap, {
      left: '210px', top: '1157px', width: '48px', height: '48px',
      borderRadius: '50%', background: C.or, border: '7px solid #FFFFFF',
      boxShadow: '0 6px 24px rgba(255,107,53,.48)',
      opacity: pLine.toFixed(3), transform: `scale(${lerp(0.6, 1.0, pLine).toFixed(3)})`, zIndex: 14
    });
  }

  const pCap = slideUp(t, 63.25, 0.30);
  if (pCap > 0) {
    const capBox = div(stageWrap, {
      left: '308px', top: '1132px', padding: '18px 32px',
      borderRadius: '16px', background: C.or,
      boxShadow: '0 16px 40px rgba(255,107,53,.32)',
      display: 'flex', alignItems: 'center', gap: '18px',
      opacity: pCap.toFixed(3), transform: `scale(${(lerp(1.16, 1.0, pCap) + 0.02 * Math.sin(pAll * 14)).toFixed(4)})`, zIndex: 15
    });
    div(capBox, { position: 'static', font: `900 44px/1 ${EN}`, color: '#FFFFFF' }, '0.68–0.70');
    div(capBox, { position: 'static', font: `900 32px/1 ${ZH}`, color: '#FFF0E9' }, '拟议上限 ⚠');
  }
};

// ---------------------------------------------------------------------------
// 5c (64.80-73.17s): 切回 Sam 实拍收因果“看不懂 → 更难控制”
// ---------------------------------------------------------------------------
D.s5c = t => {
  vid('s5c', t, {
    z0: 1.00 + 0.007 * (t - 64.80) + 0.05 * eo(pg(t, 68.54, 0.28)),
    push: 0
  });
  topShade(360, 0.60);
  speakerBadge(56, 1340, 'Sam Altman', 'OpenAI CEO', C.or);
  if (t >= 69.10) {
    bigT(t, 69.10, 56, 142, '看不懂', { fs: 72, col: C.cy, st: 12, z: 16 });
  }
  if (t >= 71.10) {
    bigT(t, 71.10, 316, 142, `<span style="color:#fff">→</span> 更难控制`, { fs: 72, col: C.or, st: 12, z: 16 });
  }
};

// ---------------------------------------------------------------------------
// 6a (73.17-92.06s): Sam 连续 18.9s 实拍（加速派 -> 2026.09 暂停 + 罕见喊刹车印章 -> 把未来抓在自己手里）
// ---------------------------------------------------------------------------
D.s6a = t => {
  vid('s6a', t, {
    z0: 1.00 + 0.005 * (t - 73.17) + 0.05 * eo(pg(t, 80.64, 0.30)),
    push: 0
  });
  topShade(440, 0.70);

  if (t < 89.75) {
    const outSlide = eo(pg(t, 89.45, 0.30));
    speakerBadge(lerp(56, -420, outSlide), 1342, 'Sam Altman', 'OpenAI CEO · 天生加速派', C.or);
  }

  // 73.40-79.20s: 天生技术加速派胶囊
  const opAcc = fadeBand(t, 73.40, 79.20, 0.28, 0.36);
  if (opAcc > 0) {
    const pIn = eo(pg(t, 73.40, 0.28));
    addPillFade(56, 132, '天生技术加速派', C.yw, opAcc, lerp(14, 0, pIn), { dark: true, fs: 24, pad: '9px 22px', z: 20 });
  }

  // 79.60-87.90s: Option 3 KF7 验证零遮挡双件（2026.09 暂停训练 + 罕见喊刹车斜印章）
  const opSep = fadeBand(t, 79.60, 87.90, 0.28, 0.38);
  if (opSep > 0) {
    const pIn = eo(pg(t, 79.60, 0.28));
    addPillFade(56, 132, '2026.09 · 曾暂停最强模型训练', C.amber, opSep, lerp(14, 0, pIn), { dark: true, fs: 24, pad: '9px 22px', z: 20 });
  }

  const opSt = fadeBand(t, 80.80, 87.90, 0.22, 0.38);
  if (opSt > 0) {
    const pIn = eo(pg(t, 80.80, 0.22));
    const stEl = stamp(636, 182, '罕见喊刹车', C.or, { fs: 46, rot: -9, bg: 'rgba(14,16,22,.88)', z: 22 });
    stEl.style.opacity = opSt.toFixed(3);
    stEl.style.transform = `rotate(-9deg) scale(${lerp(1.55, 1.0, pIn).toFixed(4)})`;
  }

  // 90.00-92.06s: 收句绿胶囊
  const pEnd = slideUp(t, 90.00, 0.30);
  if (pEnd > 0) {
    addPillFade(300, 1378, '✓ 把未来抓在人类自己手里', C.mint, pEnd, lerp(18, 0, pEnd), { dark: true, fs: 28, pad: '10px 26px', z: 22 });
  }
};

// ---------------------------------------------------------------------------
// 6b (92.06-105.99s): Sam 推近跳切实拍（FULL RSI 术语 + 动态红区仪表盘 + 行业共同上限）
// ---------------------------------------------------------------------------
D.s6b = t => {
  vid('s6b', t, {
    z0: 1.08 + 0.005 * (t - 92.06) + 0.05 * eo(pg(t, 100.80, 0.30)),
    push: 0
  });
  topShade(440, 0.72);

  // 0.14s 短促压暗跳切过渡，区分同机位跳剪
  if (t < 92.20) {
    div(root, { inset: 0, background: '#000', opacity: (0.45 * (1 - (t - 92.06) / 0.14)).toFixed(3), zIndex: 35, pointerEvents: 'none' });
  }

  // 92.25-100.85s: Option 3 KF8 左下 FULL RSI 标签
  const opRsi = fadeBand(t, 92.25, 100.85, 0.28, 0.35);
  if (opRsi > 0) {
    const pIn = eo(pg(t, 92.25, 0.28));
    addPillFade(56, 1364, 'FULL RSI · AI 自己升级自己', C.cy, opRsi, lerp(16, 0, pIn), { dark: true, fs: 24, pad: '9px 22px', z: 20 });
  }

  // 95.20-100.85s: Option 3 KF8 左上动态指针半圆仪表盘（指针由绿+62°滑落左红-65°）
  const opGauge = fadeBand(t, 95.20, 100.85, 0.28, 0.35);
  if (opGauge > 0) {
    const pIn = eo(pg(t, 95.20, 0.28));
    const ang = lerp(62, -65, eo(pg(t, 95.60, 2.90)));
    const rad = ang * Math.PI / 180;
    const nx = (170 + 100 * Math.sin(rad)).toFixed(1);
    const ny = (144 - 100 * Math.cos(rad)).toFixed(1);
    const warn = t >= 98.10;
    const bCol = warn ? 'rgba(255,77,79,.55)' : 'rgba(255,212,59,.45)';
    const glCol = warn ? C.err : C.amber;

    const card = div(root, {
      left: '56px', top: '118px', width: '436px', height: '210px',
      borderRadius: '20px', background: 'rgba(14,16,22,.84)',
      border: `2px solid ${bCol}`, boxShadow: glowBox(glCol, 18),
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
      paddingTop: '4px', opacity: opGauge.toFixed(3),
      transform: `translateY(${lerp(-18, 0, pIn).toFixed(1)}px)`, zIndex: 20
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
      color: warn ? '#FF7A6B' : '#FFD43B', letterSpacing: '1px'
    }, warn ? '不出事把握：低' : '安全把握评估');
  }

  // 101.20-105.99s: 收官大字 + 极简双胶囊（紧贴左侧高区彻底避开 Sam 发顶）
  if (t >= 101.20) {
    bigT(t, 101.20, 56, 126, '行业共同上限', { fs: 72, col: C.mint, st: 12, z: 16 });
  }
  const p1 = slideUp(t, 102.60, 0.25);
  if (p1 > 0) addPillFade(56, 218, '✓ 管住速度', C.mint, p1, lerp(14, 0, p1), { dark: true, fs: 22, pad: '7px 16px', z: 20 });
  const p2 = slideUp(t, 103.50, 0.25);
  if (p2 > 0) addPillFade(242, 218, '✓ 管住边界', C.cy, p2, lerp(14, 0, p2), { dark: true, fs: 22, pad: '7px 16px', z: 20 });
};

// ---------------------------------------------------------------------------
// outro (105.99-107.39s): Sam 最后一帧柔和微虚化定格 + 开放互动提问
// ---------------------------------------------------------------------------
D.outro = t => {
  const p = eo(PP('outro', t));
  vid('outro', t, {
    hold: 0, z0: 1.07, push: 0.08,
    f: `blur(${lerp(0, 7, p).toFixed(2)}px) brightness(${lerp(1, 0.50, p).toFixed(2)})`
  });
  div(root, {
    left: '64px', right: '64px', top: '760px', textAlign: 'center',
    font: `900 58px/1.38 ${ZH}`, color: '#FFFFFF',
    webkitTextStroke: '10px #111317', paintOrder: 'stroke fill',
    opacity: p, transform: `translateY(${lerp(28, 0, p)}px) scale(${lerp(0.95, 1.0, p)})`, zIndex: 24
  }, `如果 AI 实验室真定下“<span style="color:${C.mint}">智力上限</span>”，<br>你觉得各家守得住吗？`);
};

function render(t) {
  root.innerHTML = '';
  root.style.background = '#000';
  const s = SH.find(x => t >= x.a && t < x.b) || SH[SH.length - 1];
  if (s && D[s.id]) D[s.id](t);
  if (t < 105.99) caps(t);
  hud(t / TOTAL);
}
window.render = render;
