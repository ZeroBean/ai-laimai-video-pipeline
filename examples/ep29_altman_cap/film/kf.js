// 关键帧：renderKF(n)，8 张终稿画质静帧（v3 极简凭证版：局部放大真网页高亮剪报 + 纯视觉隐喻，绝无整页密字截图）
const KTOTAL = 107.39;

// 内部与 scenes.js 共享的局部辅助：说话人名牌 / 顶部渐暗护底 / 彩色胶囊标签 / 局部原件特写切片
function speakerBadge(x, y, name, role, col) {
  const box = div(root, {
    left: x + 'px', top: y + 'px',
    padding: '14px 24px 14px 20px',
    borderRadius: '14px',
    background: 'rgba(14,16,22,.82)',
    border: '1px solid rgba(255,255,255,.14)',
    borderLeft: `7px solid ${col}`,
    boxShadow: '0 14px 36px rgba(0,0,0,.38)',
    zIndex: 22
  });
  div(box, { position: 'static', font: `900 34px/1.15 ${EN},${ZH}`, color: '#FFFFFF' }, name);
  div(box, { position: 'static', marginTop: '4px', font: `700 22px/1.2 ${ZH}`, color: col }, role);
}

function topShade(h = 440, op = 0.72) {
  div(root, {
    left: 0, top: 0, width: W + 'px', height: h + 'px',
    background: `linear-gradient(180deg, rgba(12,14,19,${op}) 0%, rgba(12,14,19,0) 100%)`,
    zIndex: 4, pointerEvents: 'none'
  });
}

function pill(x, y, text, col, o = {}) {
  return div(root, {
    left: x + 'px', top: y + 'px',
    padding: o.pad || '9px 20px',
    borderRadius: '999px',
    background: o.bg || (o.dark ? 'rgba(14,16,22,.84)' : col),
    border: o.border || (o.dark ? `2px solid ${col}` : 'none'),
    font: `800 ${o.fs || 24}px/1.15 ${ZH}`,
    color: o.tc || (o.dark ? col : '#FFFFFF'),
    letterSpacing: '0.5px',
    boxShadow: o.sh || 'none',
    zIndex: o.z || 22,
    whiteSpace: 'nowrap'
  }, text);
}

// 局部放大真网页高亮特写切片（上下同色柔光羽化 + 不透明实底轻角标，绝不串字重影）
function macroStrip(src, x, y, w, h, o = {}) {
  const bg = o.bg || '#FAF9F5';
  const fadeH = o.fadeH || 64;
  const card = div(root, {
    left: x + 'px', top: y + 'px', width: w + 'px', height: h + 'px',
    overflow: 'hidden', borderRadius: (o.r || 18) + 'px', background: bg,
    border: o.border || '2px solid rgba(28,31,36,.10)',
    boxShadow: o.sh || '0 24px 64px rgba(0,0,0,.16)',
    transform: o.rot ? `rotate(${o.rot}deg)` : 'none',
    zIndex: o.z || 10
  });
  img(card, src, { left: (o.ix || 0) + 'px', top: (o.iy || 0) + 'px', width: (o.iw || w) + 'px' });
  div(card, { left: 0, right: 0, top: 0, height: fadeH + 'px', background: `linear-gradient(180deg, ${bg} 18%, ${bg}00 100%)`, zIndex: 4 });
  div(card, { left: 0, right: 0, bottom: 0, height: fadeH + 'px', background: `linear-gradient(0deg, ${bg} 18%, ${bg}00 100%)`, zIndex: 4 });
  if (o.tag) {
    div(card, {
      right: '16px', bottom: '12px', padding: '5px 14px', borderRadius: '8px',
      background: bg, border: '1px solid rgba(28,31,36,.16)',
      boxShadow: '0 4px 12px rgba(0,0,0,.08)',
      font: `700 20px ${EN},${ZH}`, color: '#4A5058', zIndex: 8
    }, o.tag);
  }
  return card;
}

// SVG 小锁与盾锁复用片段（仅用于关键帧，不写长字）
const svgLockOld = (col = '#7C8490') => `
  <svg width="210" height="230" viewBox="0 0 210 230">
    <path d="M55 98V66a50 50 0 0 1 100 0v32" fill="none" stroke="${col}" stroke-width="20" stroke-linecap="round"/>
    <rect x="26" y="96" width="158" height="122" rx="24" fill="${col}"/>
    <circle cx="105" cy="147" r="16" fill="#F3F4F1"/>
    <rect x="98" y="155" width="14" height="30" rx="6" fill="#F3F4F1"/>
  </svg>`;

const svgLockNew = (col = '#10A37F') => `
  <svg width="220" height="240" viewBox="0 0 220 240">
    <path d="M110 12L200 48v74c0 54-38 92-90 110C58 214 20 176 20 122V48z" fill="${col}"/>
    <path d="M84 114V96a26 26 0 0 1 52 0v18" fill="none" stroke="#fff" stroke-width="11" stroke-linecap="round"/>
    <rect x="68" y="112" width="84" height="66" rx="14" fill="#fff"/>
    <circle cx="110" cy="142" r="9" fill="${col}"/>
    <rect x="106" y="146" width="8" height="16" rx="3" fill="${col}"/>
  </svg>`;

function renderKF(n) {
  // -------------------------------------------------------------------------
  // KF 1 (3.8s): Erik 实拍主景 + 右/左上磨砂绿盾徽标（9 家科技巨头 · 换后量子锁）
  // -------------------------------------------------------------------------
  if (n === 1) {
    footage('img/st_erik.jpg', { s: 1.03 });
    topShade(380, 0.68);

    const badge = div(root, {
      left: '56px', top: '132px', padding: '13px 26px', borderRadius: '999px',
      background: 'rgba(14,16,22,.84)', border: '2px solid rgba(42,245,152,.55)',
      boxShadow: glowBox(C.mint, 16), display: 'flex', alignItems: 'center', gap: '14px', zIndex: 20
    });
    div(badge, { position: 'static', lineHeight: 0 }, `
      <svg width="30" height="34" viewBox="0 0 36 40">
        <path d="M18 2L34 9v13c0 10-7 16-16 18C9 38 2 32 2 22V9z" fill="${C.mint}"/>
        <path d="M11 20l5 5 10-10" fill="none" stroke="#0E1014" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`);
    div(badge, {
      position: 'static', font: `800 30px/1 ${ZH},${EN}`, color: '#F3FAF6', letterSpacing: '0.5px'
    }, `<span style="color:${C.mint};font-family:${EN};font-weight:900">9 家</span>科技巨头 · 换后量子锁`);

    speakerBadge(56, 1340, 'Erik Torenberg', 'a16z 合伙人 · 主持人', C.cy);
    caption(OR('后量子加密') + '。');
    hud(3.8 / KTOTAL);
    return;
  }

  // -------------------------------------------------------------------------
  // KF 2 (15.2s): 独立图卡 1/3 —— 暗底裂纹锁 SVG + “测出加密弱点” + 绿盾澄清
  // -------------------------------------------------------------------------
  if (n === 2) {
    darkStage('#0E1014', 'rgba(255,255,255,.045)', C.amber);

    div(root, {
      left: '340px', top: '356px', width: '400px', height: '400px',
      borderRadius: '50%', background: 'radial-gradient(circle, rgba(255,107,53,.20) 0%, rgba(255,107,53,0) 70%)',
      zIndex: 6
    });
    div(root, { left: '404px', top: '388px', lineHeight: 0, zIndex: 12 }, `
      <svg width="272" height="272" viewBox="0 0 480 480">
        <g transform="translate(-8, 2) rotate(-2.5 240 280)">
          <path d="M168 184V138a72 72 0 0 1 68-72v26a46 46 0 0 0-42 46v46z" fill="#FF7A33"/>
          <path d="M126 184h110l-22 66 28 54-30 92H126a26 26 0 0 1-26-26V210a26 26 0 0 1 26-26z" fill="#FF6B35"/>
        </g>
        <g transform="translate(8, -2) rotate(2.5 240 280)">
          <path d="M244 66a72 72 0 0 1 68 72v46h-26v-46a46 46 0 0 0-42-46z" fill="#FF9870"/>
          <path d="M250 184h104a26 26 0 0 1 26 26v160a26 26 0 0 1-26 26H226l30-92-28-54z" fill="#E85623"/>
        </g>
        <path d="M246 172L218 250L254 304L216 408" fill="none" stroke="#FFE5D6" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`);

    bigT(1, 0, 0, 720, '测出加密弱点', { w: W, al: 'center', fs: 86, col: '#FFFFFF', st: 0, ls: 2, z: 12 });

    const okPill = div(root, {
      left: '278px', top: '908px', width: '524px', padding: '18px 28px',
      borderRadius: '999px', background: 'rgba(16,163,127,.16)',
      border: `2px solid ${C.mint}`, boxShadow: glowBox(C.mint, 18),
      display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '16px', zIndex: 14
    });
    div(okPill, { position: 'static', lineHeight: 0 }, `
      <svg width="36" height="40" viewBox="0 0 36 40">
        <path d="M18 2L34 9v13c0 10-7 16-16 18C9 38 2 32 2 22V9z" fill="${C.mint}"/>
        <path d="M11 20l5 5 10-10" fill="none" stroke="#0E1014" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`);
    div(okPill, { position: 'static', font: `800 34px ${ZH}`, color: '#D2FCE9' }, '新标准不受影响');

    caption('挖出' + OR('严重漏洞') + '。');
    hud(15.2 / KTOTAL);
    return;
  }

  // -------------------------------------------------------------------------
  // KF 3 (24.5s): Ben 实拍主景 + 极简前提发问“只是还没破？”
  // -------------------------------------------------------------------------
  if (n === 3) {
    footage('img/st_ben_wreck.jpg', { s: 1.03 });
    topShade(400, 0.72);
    pill(56, 118, '现有加密前提', C.cy, { dark: true, fs: 24, pad: '8px 22px', z: 20 });
    bigT(1, 0, 56, 182, '只是还没破？', { fs: 76, col: '#FFFFFF', st: 12, z: 16 });
    speakerBadge(56, 1340, 'Ben Horowitz', 'a16z 联创', C.cy);
    caption('我们从没证明过它绝对安全，');
    hud(24.5 / KTOTAL);
    return;
  }

  // -------------------------------------------------------------------------
  // KF 4 (27.6s): Ben 实拍主景 + 下部超薄双行速度对比条（旧锁破防 vs 新锁换装）
  // -------------------------------------------------------------------------
  if (n === 4) {
    footage('img/st_ben_wreck.jpg', { s: 1.03 });
    topShade(220, 0.45);
    div(root, {
      left: 0, bottom: 0, width: W + 'px', height: '760px',
      background: 'linear-gradient(180deg, rgba(10,12,16,0) 0%, rgba(10,12,16,.74) 100%)', zIndex: 10
    });

    const panel = div(root, {
      left: '56px', top: '1170px', width: '968px', padding: '22px 28px',
      borderRadius: '20px', background: 'rgba(14,16,22,.84)',
      border: '1.5px solid rgba(255,255,255,.16)', boxShadow: '0 20px 54px rgba(0,0,0,.48)',
      display: 'flex', flexDirection: 'column', gap: '18px', zIndex: 18
    });
    const rows = [
      { label: '旧锁破防', pct: '100% ⚠', w: '100%', barCol: C.or, textCol: '#FF9870', glow: glowBox(C.or, 14) },
      { label: '新锁换装', pct: '38%', w: '38%', barCol: C.mint, textCol: '#9DF7CC', glow: glowBox(C.mint, 12) }
    ];
    rows.forEach(r => {
      const row = div(panel, {
        position: 'static', display: 'flex', alignItems: 'center', gap: '20px'
      });
      div(row, {
        position: 'static', width: '132px', font: `800 30px/1.1 ${ZH}`, color: '#F2F5F8', flexShrink: 0
      }, r.label);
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

    caption('但如果旧系统' + OR('先被攻破') + '，');
    hud(27.6 / KTOTAL);
    return;
  }

  // -------------------------------------------------------------------------
  // KF 5 (45.6s): 极简双速曲线（暗底纯图形，去掉底部冗长绿条）
  // -------------------------------------------------------------------------
  if (n === 5) {
    darkStage('#0E1014', 'rgba(255,255,255,.045)', C.or);
    bigT(1, 0, 64, 186, '机器时间 vs 人类时间', { fs: 68, col: '#FFFFFF', st: 0, z: 12 });

    const el = svgRoot(8);
    const defs = el('defs', {});
    defs.innerHTML = `
      <linearGradient id="gapGradV2" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#FF6B35" stop-opacity="0.42"/>
        <stop offset="100%" stop-color="#FF6B35" stop-opacity="0.06"/>
      </linearGradient>
      <filter id="glowOrV2" x="-30%" y="-30%" width="160%" height="160%">
        <feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
      </filter>
    `;

    [490, 740, 990, 1240].forEach(yy => {
      el('line', { x1: 120, y1: yy, x2: 960, y2: yy, stroke: 'rgba(255,255,255,.10)', 'stroke-width': 2, 'stroke-dasharray': yy === 1240 ? 'none' : '8 10' });
    });
    el('line', { x1: 120, y1: 390, x2: 120, y2: 1240, stroke: 'rgba(255,255,255,.22)', 'stroke-width': 2 });

    [['2024', 140], ['2025', 400], ['2026', 660], ['2027', 920]].forEach(([lbl, xx]) => {
      el('line', { x1: xx, y1: 1240, x2: xx, y2: 1256, stroke: 'rgba(255,255,255,.45)', 'stroke-width': 3 });
      txt(el, xx, 1304, lbl, { c: '#A6B0BE', fs: 30, en: true, fw: 800 });
    });

    el('path', {
      d: 'M 140 1150 C 400 1120, 620 930, 920 430 L 920 985 L 660 1045 L 400 1100 Z',
      fill: 'url(#gapGradV2)'
    });
    el('path', {
      d: 'M 140 1150 L 400 1100 L 660 1045 L 920 985',
      fill: 'none', stroke: C.cy, 'stroke-width': 9, 'stroke-linecap': 'round'
    });
    el('path', {
      d: 'M 140 1150 C 400 1120, 620 930, 920 430',
      fill: 'none', stroke: C.or, 'stroke-width': 12, 'stroke-linecap': 'round', filter: 'url(#glowOrV2)'
    });
    el('circle', { cx: 920, cy: 985, r: 11, fill: C.cy });
    el('circle', { cx: 920, cy: 430, r: 24, fill: C.or, opacity: 0.32 });
    el('circle', { cx: 920, cy: 430, r: 12, fill: '#FFD2BD' });

    txt(el, 320, 560, '机器时间', { c: '#FF9870', fs: 44, fw: 900, a: 'start' });
    txt(el, 620, 1142, '人类时间', { c: C.cy, fs: 40, fw: 800, a: 'middle' });

    el('line', { x1: 920, y1: 454, x2: 920, y2: 964, stroke: 'rgba(255,122,51,.7)', 'stroke-width': 3, 'stroke-dasharray': '8 8' });
    div(root, {
      left: '672px', top: '752px', padding: '10px 24px', borderRadius: '999px',
      background: 'rgba(255,107,53,.24)', border: `2px solid ${C.amber}`,
      font: `800 30px ${ZH}`, color: '#FFD7C4', zIndex: 14
    }, '剪刀差');

    caption('机器跑在“机器时间”里，');
    hud(45.6 / KTOTAL);
    return;
  }

  // -------------------------------------------------------------------------
  // KF 6 (61.8s): 独立图卡 3/3 —— 纯竖向“AI 智商刻度尺”（还原 v2 纯图形无底条）
  // -------------------------------------------------------------------------
  if (n === 6) {
    paper();
    pill(64, 152, '困惑度标尺', C.gr, { fs: 24, pad: '8px 20px' });
    bigT(1, 0, 64, 218, '越往下 · 模型越聪明', { fs: 62, col: C.ink, st: 0, z: 12 });

    // 竖向测温刻度轨道
    div(root, {
      left: '214px', top: '364px', width: '40px', height: '970px',
      borderRadius: '20px', background: '#DFE3DC', zIndex: 6
    });
    div(root, {
      left: '214px', top: '364px', width: '40px', height: '816px',
      borderRadius: '20px',
      background: `linear-gradient(180deg, ${C.cy} 0%, ${C.gr} 52%, ${C.or} 100%)`,
      boxShadow: '0 8px 28px rgba(16,163,127,.22)', zIndex: 7
    });

    const marks = [
      { y: 406, num: '0.99', label: 'GPT-3.5 对话', col: C.ink, subC: C.sub, dotC: C.cy },
      { y: 650, num: '0.91', label: 'GPT-4 推理', col: C.ink, subC: C.sub, dotC: '#25B79C' },
      { y: 896, num: '0.76', label: '攻克数学难题', col: C.gr, subC: '#0C513D', dotC: C.gr }
    ];
    marks.forEach(mk => {
      div(root, {
        left: '220px', top: (mk.y + 12) + 'px', width: '28px', height: '28px',
        borderRadius: '50%', background: '#FFFFFF', border: `6px solid ${mk.dotC}`, zIndex: 12
      });
      div(root, {
        left: '310px', top: (mk.y - 8) + 'px', display: 'flex', alignItems: 'baseline', gap: '24px', zIndex: 12
      }, `<span style="font:900 58px/1 ${EN};color:${mk.col}">${mk.num}</span><span style="font:800 34px/1.2 ${ZH};color:${mk.subC}">${mk.label}</span>`);
    });

    div(root, {
      left: '64px', top: '1178px', width: '952px', height: '6px',
      borderRadius: '3px', background: C.or, boxShadow: '0 0 22px rgba(255,107,53,.55)', zIndex: 11
    });
    div(root, {
      left: '210px', top: '1157px', width: '48px', height: '48px',
      borderRadius: '50%', background: C.or, border: '7px solid #FFFFFF',
      boxShadow: '0 6px 24px rgba(255,107,53,.48)', zIndex: 14
    });
    const capBox = div(root, {
      left: '308px', top: '1132px', padding: '18px 32px',
      borderRadius: '16px', background: C.or,
      boxShadow: '0 16px 40px rgba(255,107,53,.32)',
      display: 'flex', alignItems: 'center', gap: '18px', zIndex: 15
    });
    div(capBox, { position: 'static', font: `900 44px/1 ${EN}`, color: '#FFFFFF' }, '0.68–0.70');
    div(capBox, { position: 'static', font: `900 32px/1 ${ZH}`, color: '#FFF0E9' }, '拟议上限 ⚠');

    caption('社会需要给 AI 划一条' + GN('智力上限') + '，');
    hud(61.8 / KTOTAL);
    return;
  }

  // -------------------------------------------------------------------------
  // KF 7 (83.5s): Sam 实拍主景 + 2026.09 暂停徽标 + 右上倾斜印章“罕见喊刹车”
  // -------------------------------------------------------------------------
  if (n === 7) {
    footage('img/st_sam_accel.jpg', { s: 1.03 });
    topShade(440, 0.72);
    pill(56, 132, '2026.09 · 曾暂停最强模型训练', C.amber, { dark: true, fs: 24, pad: '9px 22px', z: 20 });
    stamp(636, 182, '罕见喊刹车', C.or, { fs: 46, rot: -9, bg: 'rgba(14,16,22,.88)', z: 22 });
    speakerBadge(56, 1342, 'Sam Altman', 'OpenAI CEO · 天生加速派', C.or);
    caption('这也是一个令人遗憾的结论。');
    hud(83.5 / KTOTAL);
    return;
  }

  // -------------------------------------------------------------------------
  // KF 8 (98.5s): Sam 近景实拍 + 极简指针仪表盘（去掉长条文字）
  // -------------------------------------------------------------------------
  if (n === 8) {
    footage('img/st_sam_rsi.jpg', { s: 1.05 });
    topShade(450, 0.72);

    // 左上空白区极简半圆仪表盘（指针明显跌入左红区，完全避开 Sam 头发）
    const card = div(root, {
      left: '56px', top: '118px', width: '436px', height: '210px',
      borderRadius: '20px', background: 'rgba(14,16,22,.84)',
      border: '2px solid rgba(255,77,79,.55)', boxShadow: glowBox(C.err, 18),
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
      paddingTop: '4px', zIndex: 20
    });
    div(card, { position: 'static', lineHeight: 0 }, `
      <svg width="286" height="136" viewBox="0 0 340 162">
        <path d="M 46 144 A 124 124 0 0 1 294 144" fill="none" stroke="rgba(255,255,255,.12)" stroke-width="22" stroke-linecap="round"/>
        <path d="M 46 144 A 124 124 0 0 1 99 42" fill="none" stroke="#FF4D4F" stroke-width="22" stroke-linecap="round"/>
        <path d="M 118 31 A 124 124 0 0 1 222 31" fill="none" stroke="#FFD43B" stroke-width="22" stroke-linecap="round"/>
        <path d="M 241 42 A 124 124 0 0 1 294 144" fill="none" stroke="#2AF598" stroke-width="22" stroke-linecap="round"/>
        <line x1="170" y1="144" x2="78" y2="102" stroke="#FFFFFF" stroke-width="8" stroke-linecap="round"/>
        <circle cx="170" cy="144" r="14" fill="#FFFFFF"/>
        <circle cx="170" cy="144" r="7" fill="#FF4D4F"/>
      </svg>`);
    div(card, {
      position: 'static', marginTop: '2px', font: `900 32px/1.1 ${ZH}`, color: '#FF7A6B', letterSpacing: '1px'
    }, '不出事把握：低');

    // 左下轻注 FULL RSI 术语（极短 10 字）
    pill(56, 1364, 'FULL RSI · AI 自己升级自己', C.cy, { dark: true, fs: 24, pad: '9px 22px' });

    caption('我的把握其实' + OR('并不算高') + '。');
    hud(98.5 / KTOTAL);
  }
}

window.renderKF = renderKF;
