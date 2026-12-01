// 「AI来龙去脉」动效样例库目录（编号 M01~M10 永久固定，直跑 templates/episode/film/kit.js）
// 每条包含：id / name / fn / dur / heroT（静止海报最佳帧）/ tags / styles / when / avoid / prompt / code / render(t)

(function () {
  // 生成精致的内联 SVG 仿真网页原件（供 M02/M06 离线零依赖演示，实际制作时替换为 webhl.py 真实截图）
  function mockArticleDataUri(masthead, accent, dateStr, title, lead, highlightText, body2) {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="900" height="660" viewBox="0 0 900 660">
      <rect width="900" height="660" fill="#FFFFFF"/>
      <rect width="900" height="82" fill="${accent}"/>
      <text x="44" y="53" fill="#FFFFFF" font-family="sans-serif" font-size="30" font-weight="900" letter-spacing="2">${masthead}</text>
      <text x="856" y="51" text-anchor="end" fill="#FFFFFF" opacity="0.85" font-family="sans-serif" font-size="20" font-weight="600">${dateStr}</text>
      <text x="44" y="156" fill="#14171A" font-family="sans-serif" font-size="38" font-weight="900">${title}</text>
      <line x1="44" y1="186" x2="856" y2="186" stroke="#E5E7EB" stroke-width="2"/>
      <text x="44" y="242" fill="#4B5563" font-family="sans-serif" font-size="24">${lead}</text>
      <rect x="40" y="280" width="810" height="58" rx="6" fill="#B5F23A" opacity="0.72"/>
      <text x="52" y="319" fill="#111317" font-family="sans-serif" font-size="28" font-weight="900">${highlightText}</text>
      <text x="44" y="392" fill="#4B5563" font-family="sans-serif" font-size="24">${body2}</text>
      <rect x="44" y="438" width="760" height="16" rx="4" fill="#E5E7EB"/>
      <rect x="44" y="472" width="690" height="16" rx="4" fill="#E5E7EB"/>
      <rect x="44" y="506" width="730" height="16" rx="4" fill="#E5E7EB"/>
      <rect x="44" y="556" width="210" height="36" rx="6" fill="#F3F4F6"/>
      <text x="60" y="581" fill="#6B7280" font-family="sans-serif" font-size="18" font-weight="700">来源：公开权威报道示意</text>
    </svg>`;
    return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  }

  const ART_1 = mockArticleDataUri(
    '科技日报 · NEWS', '#1D4ED8', '2025-07-24',
    'AI 模型取得国际数学奥赛金牌级成绩',
    '多家头部实验室宣布推理模型在 IMO 竞赛中跨过金牌线，',
    'AI 首次在长链条数学证明题上达到人类奥赛金牌水平',
    '引发学术界对自动化定理证明与形式化工具链的高度关注。'
  );
  const ART_2 = mockArticleDataUri(
    'NATURE · BRIEFING', '#B91C1C', '2026-11-20',
    'Claude 协助数学家提交黎曼猜想形式化证明',
    '经过 41 天协作，研究团队公布了长达 1700 万行的 Lean 代码，',
    'Lean 与 Mathlib 社区联合确认多轮独立机器检查通过',
    '但数学家仍需数年时间消化其中的高维几何构造思路。'
  );

  window.MOTION_DEMOS = [
    {
      id: 'M01',
      name: '3D 玻璃层光束穿透',
      en: 'glassStack3D',
      dur: 3.6,
      heroT: 3.1,
      tags: ['原理', '暗底', '3D'],
      styles: ['⑤ 深色状态色', '⑨ 暗金总图', '⑩ 蓝图纸', '⑪ 场景接力'],
      when: '讲跨学科融合、多技术串联、模型蒸馏路径、产业链多层传导。',
      avoid: '卡片不超过 5 层，单次停留 ≤4s，避免信息塞得太满。',
      prompt: '该镜头使用动效样例 M01（3D 玻璃层光束穿透，调用 kit.js 的 glassStack3D）：4 层半透明暗底玻璃卡先平面交叠亮出「共有区域」，再转向 3D Z 轴纵深并用高亮光束穿透逐层点亮。',
      code: `darkStage('#0E1014', 'rgba(255,255,255,.045)', C.amber);
glassStack3D(t, t0, [
  { tag: '科学领域', title: '解析数论', sub: 'ζ(s) 临界带' },
  { tag: '科学领域', title: '高维几何', sub: '自守代数簇' },
  { tag: '科学领域', title: '特殊函数', sub: 'Theta 提升' },
  { tag: '科学领域', title: '素数分布', sub: '误差上限估计' },
], { d: 3.2, coreLabel: '共有区域' });`,
      render(t) {
        darkStage('#0E1014', 'rgba(255,255,255,.045)', C.amber);
        bgWord(t, 0.0, '融合', { y: 150, fs: 280, op: 0.07 });
        glassStack3D(t, 0.1, [
          { tag: '科学领域', title: '解析数论', sub: 'ζ(s) 临界带' },
          { tag: '科学领域', title: '高维几何', sub: '自守代数簇' },
          { tag: '科学领域', title: '特殊函数', sub: 'Theta 提升' },
          { tag: '科学领域', title: '素数分布', sub: '误差上限估计' },
        ], { d: 3.1, coreLabel: '共有区域' });
        caption('AI把不同分支的定理' + OR('穿成了一条线') + '。');
        hud(cl(t / 3.6));
      }
    },
    {
      id: 'M02',
      name: '桌台证据叠落',
      en: 'evidenceDrop',
      dur: 3.2,
      heroT: 2.6,
      tags: ['举证', '亮底', '原件'],
      styles: ['③ 原件+时间轴', '⑥ 纸面桌面'],
      when: '多篇权威报道、论文或官方声明连环甩证据，替代干巴巴的全屏切图。',
      avoid: '单屏叠落 2–3 张为佳，每张截图务必先用 webhl.py 就地汉化高亮核心句。',
      prompt: '该镜头使用动效样例 M02（桌台证据叠落，调用 kit.js 的 evidenceDrop）：浅灰网格工作台 + 左侧档案页签，2–3 张真网页原件带微倾角度和深投影按节拍逐张叠落。',
      code: `evidenceDrop(t, [
  { src: 'img/web_imo.png', t0: S(2), rot: -2.2, x: 96, y: 240, w: 900, h: 660, label: '科技日报 · 2025-07' },
  { src: 'img/web_rh.png',  t0: S(3), rot:  1.8, x: 108, y: 540, w: 900, h: 660, label: 'Nature · 2026-11' }
], { tab: '01' });`,
      render(t) {
        evidenceDrop(t, [
          { src: ART_1, t0: 0.2, rot: -2.2, x: 96, y: 240, w: 900, h: 660, label: '科技日报 · 2025-07' },
          { src: ART_2, t0: 1.4, rot: 1.8, x: 108, y: 550, w: 900, h: 660, label: 'Nature · 2026-11' },
        ], { tab: '01' });
        caption('短短一年，AI从竞赛题冲到了' + OR('黎曼猜想') + '。');
        hud(cl(t / 3.2));
      }
    },
    {
      id: 'M03',
      name: '公式 3D 逐级校验阶梯',
      en: 'stepVerify',
      dur: 4.8,
      heroT: 3.1,
      tags: ['原理', '暗底', '校验'],
      styles: ['⑤ 深色状态色', '⑩ 蓝图纸', '⑪ 场景接力'],
      when: '讲机器验证、长链条推理、代码排障或风控规则的逐步推进与报错重来。',
      avoid: '绝不加火柴人/像素小人角色；步骤控制在 4–5 级，每行文字简短有力。',
      prompt: '该镜头使用动效样例 M03（公式 3D 逐级校验阶梯，调用 kit.js 的 stepVerify）：暗底发光阶梯逐级由待审橙转通过绿，报错步骤红框闪震后自动修正转绿，不画小人。',
      code: `darkStage('#0E1014', 'rgba(255,255,255,.045)', C.mint);
stepVerify(t, [
  { text: '1 + 1',           tPass: t0 + 0.6 },
  { text: '= 1 + succ 0',    tPass: t0 + 1.3 },
  { text: '= succ (1 + 1)',  tErr:  t0 + 2.2, fix: '= succ (1 + 0)', tFix: t0 + 3.4 },
  { text: '= succ 1',        tPass: t0 + 4.0 },
  { text: '= 2',             tPass: t0 + 4.3 },
], { t0, top: 280 });`,
      render(t) {
        darkStage('#0E1014', 'rgba(255,255,255,.045)', C.mint);
        bigT(t, 0.0, 64, 155, 'Lean 形式化逐级校验', { fs: 56, col: '#FFFFFF', st: 0 });
        stepVerify(t, [
          { text: '1 + 1', tPass: 0.6 },
          { text: '= 1 + succ 0', tPass: 1.3 },
          { text: '= succ (1 + 1)', tErr: 2.2, fix: '= succ (1 + 0)', tFix: 3.6 },
          { text: '= succ 1', tPass: 4.1 },
          { text: '= 2', tPass: 4.4 },
        ], { t0: 0.05, top: 280 });
        const msg = t >= 2.2 && t < 3.6 ? '哪一步不合规则，' + OR('机器当场报错') + '。'
          : (t >= 3.6 ? '改对之后继续验，' + GN('步步滴水不漏') + '。' : 'AI每推进一步，机器就逐行核查。');
        caption(msg);
        hud(cl(t / 4.8));
      }
    },
    {
      id: 'M04',
      name: '极简图标算术等式',
      en: 'iconEquation',
      dur: 2.8,
      heroT: 2.2,
      tags: ['反差辟谣', '亮底', '拆账'],
      styles: ['⑤ 深色状态色', '⑧ 涂黑账单', '⑥ 纸面桌面'],
      when: '2–3 秒一锤定音的辟谣、拆账或数量级反差（如 25万页 = 4页说明 + 代码）。',
      avoid: '等式右侧最多 2 项，别做成复杂公式；数字和标签保持一行不换行。',
      prompt: '该镜头使用动效样例 M04（极简图标算术等式，调用 kit.js 的 iconEquation）：纸面底上用极简图标 + 大号数字按节拍弹出「A = B + C」反差拆解。',
      code: `paper();
iconEquation(t, t0,
  { num: '25万页', label: '代码展开成自然语言', icon: 'doc', col: C.amber },
  [
    { num: '4页',      label: '正式数学说明', icon: 'doc',  col: C.ink },
    { num: '1700万行', label: 'Lean 校验代码', icon: 'code', col: '#16A34A' }
  ], { top: 360 }
);`,
      render(t) {
        paper();
        bigT(t, 0.0, 64, 175, '25 万页到底是什么？', { fs: 60, col: C.ink, st: 0 });
        iconEquation(t, 0.15,
          { num: '25万页', label: '代码展开成自然语言', icon: 'doc', col: C.amber },
          [
            { num: '4页', label: '正式数学说明', icon: 'doc', col: C.ink },
            { num: '1700万行', label: 'Lean 校验代码', icon: 'code', col: '#16A34A' }
          ],
          { top: 360 }
        );
        caption('正式数学说明，其实只有' + OR('四页') + '。');
        hud(cl(t / 2.8));
      }
    },
    {
      id: 'M05',
      name: '背景低透明巨字强调',
      en: 'bgWord + bigT',
      dur: 2.4,
      heroT: 1.6,
      tags: ['转折强调', '暗底', '实拍叠字'],
      styles: ['② 大字压实拍', '⑪ 场景接力'],
      when: '口播砸出单字/双字关键转折（如“所有”“免费”“失控”）时在背后撑出纵深层次。',
      avoid: '背景巨字仅限 1–3 字且透明度 ≤0.22，不可抢夺前景主体与字幕可读性。',
      prompt: '该镜头使用动效样例 M05（背景巨字强调，调用 kit.js 的 bgWord + bigT）：在实拍或主画面背后弹出超大低透明关键词，前景配精炼大字强化重音。',
      code: `darkStage('#12151C', 'rgba(255,255,255,.035)', C.amber);
bgWord(t, t0, '所有', { y: 460, fs: 420, op: 0.16, ls: 60 });
bigT(t, t0 + 0.15, 50, 610, '不是验完一亿个', { w: 980, al: 'center', fs: 86, col: '#FFFFFF' });
bigT(t, t0 + 0.55, 50, 750, '而是证明' + OR('无穷多个'), { w: 980, al: 'center', fs: 94, col: '#FFFFFF' });`,
      render(t) {
        darkStage('#12151C', 'rgba(255,255,255,.035)', C.amber);
        bgWord(t, 0.1, '所有', { y: 460, fs: 420, op: 0.16, ls: 60 });
        bigT(t, 0.25, 50, 610, '不是验完一亿个', { w: 980, al: 'center', fs: 82, col: '#FFFFFF' });
        bigT(t, 0.75, 50, 745, '而是证明' + OR('无穷多个'), { w: 980, al: 'center', fs: 92, col: '#FFFFFF' });
        caption('注意，难就难在' + OR('所有') + '零点。');
        hud(cl(t / 2.4));
      }
    },
    {
      id: 'M06',
      name: '原件荧光笔扫过 + 红框标注',
      en: 'marker + boxT + tagT',
      dur: 3.0,
      heroT: 2.3,
      tags: ['举证', '亮底', '原件'],
      styles: ['③ 原件+时间轴', '⑥ 纸面桌面', '② 大字压实拍'],
      when: '在真实网页、论文、公告或财报页面中迅速锁定 1 句核心原话和出处标签。',
      avoid: '单屏只标 1–2 处重点，不要整屏涂满荧光色。',
      prompt: '该镜头使用动效样例 M06（原件荧光笔+红框标注，调用 kit.js 的 page + marker + boxT + tagT）：真网页原件微推，荧光笔横向扫过关键句，红框弹出并挂来源标签。',
      code: `paper();
page('img/web_report.png', 70, 310, 940, 720, { r: 12, rot: -0.8 });
marker(t, t0 + 0.3, 114, 595, 845, 62, '#FFE066', { a: 0.55 });
boxT(t, t0 + 0.9, 108, 592, 855, 68, C.or);
tagT(t, t0 + 1.2, 108, 495, 'Nature · 2026-11-20 官方报道');`,
      render(t) {
        paper();
        const k = 1 + 0.04 * eo(pg(t, 0, 3.0));
        const b = page(ART_2, 70, 330, 940, 690, { r: 14, rot: -0.6 });
        b.style.transform = `rotate(-0.6deg) scale(${k})`;
        marker(t, 0.35, 112, 620, 845, 62, '#FFE066', { a: 0.45, z: 8 });
        boxT(t, 0.95, 110, 618, 850, 66, C.or, { z: 12 });
        tagT(t, 1.35, 70, 245, 'Nature · 2026-11-20 官方报道', { z: 15 });
        caption('社区多轮独立验证，' + OR('全部通过机检') + '。');
        hud(cl(t / 3.0));
      }
    },
    {
      id: 'M07',
      name: '动态滚数 + 倾斜印章定调',
      en: 'num + stampT',
      dur: 2.8,
      heroT: 2.1,
      tags: ['反差辟谣', '亮底', '数据'],
      styles: ['⑥ 纸面桌面', '⑦ 双色报纸', '⑧ 涂黑账单'],
      when: '需要把一个震撼数字（耗时、金额、行数）快速滚出高潮，再盖章一锤定音。',
      avoid: '印章角度保持 -6°~-10°，别盖住主数字；全片盖章最多出现 2 次。',
      prompt: '该镜头使用动效样例 M07（动态滚数+印章定调，调用 kit.js 的 num + stampT）：核心大数字快速滚动冲顶，随后半透明边框印章由大砸小旋转落定。',
      code: `paper();
const n = num(t, t0, 1700, 1.1);
bigT(t, t0, 60, 560, n + '<span style="font-size:88px"> 万行</span>', { w: 960, al: 'center', fs: 190, col: C.ink, st: 0 });
stampT(t, t0 + 1.25, 580, 440, '机器验过', C.gr, { rot: -10, fs: 54 });`,
      render(t) {
        paper();
        div(root, { left: '64px', right: '64px', top: '430px', textAlign: 'center', font: `700 38px ${ZH}`, color: C.sub }, 'Anthropic 公布的 Lean 证明代码量');
        const v = num(t, 0.1, 1700, 1.1);
        bigT(t, 0.05, 50, 530, `${v}<span style="font-size:82px;color:${C.or}"> 万行</span>`, { w: 980, al: 'center', fs: 184, col: C.ink, st: 0, ff: EN });
        div(root, { left: '160px', right: '160px', top: '790px', height: '4px', background: C.line });
        div(root, { left: '64px', right: '64px', top: '835px', textAlign: 'center', font: `700 36px ${ZH}`, color: C.sub }, '耗时 41 天 · 人类一时半会儿还消化不了');
        stampT(t, 1.25, 625, 920, '机检通过', '#16A34A', { rot: -10, fs: 50 });
        caption('公布的不是论文，而是' + OR('一千七百万行代码') + '。');
        hud(cl(t / 2.8));
      }
    },
    {
      id: 'M08',
      name: '暗底临界线连续推演（防闷点）',
      en: 'darkStage + svgRoot',
      dur: 4.0,
      heroT: 3.1,
      tags: ['原理', '暗底', '数据'],
      styles: ['⑤ 深色状态色', '⑩ 蓝图纸', '⑪ 场景接力'],
      when: '无 BGM 竖屏讲数学/曲线/阈值趋势，靠同一空间内路径描边+发光点+指数滚数防闷点。',
      avoid: '每 1.5–2 秒必须有新点亮或滚数变化，确保通过 dull_scan 3.0 检测。',
      prompt: '该镜头使用动效样例 M08（暗底临界线连续推演，参考 kit.js darkStage + svgRoot）：深炭黑底上斜向坐标轴自动描边、波浪零点逐个点亮并触发指数级计数。',
      code: `darkStage('#0E1014', 'rgba(255,255,255,.04)', C.mint);
// 用 svgRoot() 画斜向 Re=0.5 临界线与正弦波，结合 pg(t) 控制 stroke-dashoffset 与零点依次发光 + 滚数`,
      render(t) {
        darkStage('#0E1014', 'rgba(255,255,255,.04)', C.mint);
        const el = svgRoot(5);
        const pLine = eo(pg(t, 0.0, 0.9));
        const pWave = eo(pg(t, 0.5, 1.4));
        const pCount = eo(pg(t, 1.4, 2.2));

        // 斜向透视坐标轴 Re(s) = 0.5
        const x0 = 130, y0 = 1140, x1 = 960, y1 = 440;
        const dx = x1 - x0, dy = y1 - y0;
        el('line', { x1: x0, y1: y0, x2: x0 + dx * pLine, y2: y0 + dy * pLine, stroke: C.mint, 'stroke-width': 6, 'stroke-linecap': 'round' });
        el('line', { x1: x0, y1: y0, x2: x0 + dx * pLine, y2: y0 + dy * pLine, stroke: C.mint, 'stroke-width': 18, opacity: 0.2, 'stroke-linecap': 'round' });

        // 沿轴正弦波（逐段绘制）
        const pts = [];
        const steps = 120;
        const maxI = Math.floor(steps * pWave);
        for (let i = 0; i <= maxI; i++) {
          const u = i / steps;
          const bx = x0 + dx * u, by = y0 + dy * u;
          const amp = Math.abs(Math.sin(u * Math.PI * 5)) * 125;
          pts.push(`${(bx - amp * 0.55).toFixed(1)},${(by - amp * 0.82).toFixed(1)}`);
        }
        if (pts.length > 1) {
          el('polyline', { points: pts.join(' '), fill: 'none', stroke: '#E5E7EB', 'stroke-width': 4, opacity: 0.88 });
        }

        // 5 个零点沿临界线依次点亮
        for (let k = 1; k <= 5; k++) {
          const u = k / 5;
          const hit = pg(t, 0.7 + k * 0.24, 0.25);
          if (hit <= 0) continue;
          const px = x0 + dx * u, py = y0 + dy * u;
          el('circle', { cx: px, cy: py, r: 22 * eo(hit), fill: C.amber, opacity: 0.28 });
          el('circle', { cx: px, cy: py, r: 9 * eo(hit), fill: C.amber });
        }

        // 左下角标签 + 指数级验证计数
        div(root, { left: '84px', top: '1175px', font: `900 42px ${EN},${ZH}`, color: C.mint, textShadow: glowText(C.mint, 16) }, '实部 = 0.5');
        const expVal = Math.round(Math.pow(10, 1 + 9 * pCount));
        const cntStr = expVal.toLocaleString('en-US');
        div(root, { left: '84px', top: '230px', font: `700 32px ${ZH}`, color: '#9BA4B4' }, '电脑已验证非平凡零点');
        div(root, { left: '84px', top: '285px', font: `900 84px ${EN}`, color: '#FFFFFF', textShadow: glowText(C.amber, 16) }, cntStr);
        if (t > 2.8) {
          const pq = eo(pg(t, 2.8, 0.35));
          div(root, { right: '76px', top: '345px', width: '92px', height: '92px', borderRadius: '50%', border: `4px solid ${C.amber}`, background: `${C.amber}22`, boxShadow: glowBox(C.amber, 24), display: 'flex', alignItems: 'center', justifyContent: 'center', font: `900 54px ${EN}`, color: C.amber, opacity: pq, transform: `scale(${lerp(1.3, 1, pq)})` }, '?');
        }
        caption('验证一亿个也不够，必须证完' + GN('全部无穷个') + '。');
        hud(cl(t / 4.0));
      }
    },
    {
      id: 'M09',
      name: '双色时间轴 + 斜纹空白段',
      en: 'paper + timeline',
      dur: 3.6,
      heroT: 2.8,
      tags: ['时间线', '亮底', '对比'],
      styles: ['③ 原件+时间轴'],
      when: '多家公司发布先后对比、政策/指控时间线，以及展示“至今还在等”的空白期。',
      avoid: '母版时间轴全片最多出现 2 次，且必须靠沿轴平移或逐节点展开，不可静图站桩。',
      prompt: '该镜头使用动效样例 M09（双色时间轴+斜纹空白段）：亮纸底上水平/纵向时间轴随时间推进，节点按品牌色标出，用斜纹空白区直观画出“至今未发布”的等待期。',
      code: `paper();
// 用 svgRoot() 的 url(#hatch) 画斜纹空白段 + 双色事件节点沿轴依次弹出`,
      render(t) {
        paper();
        bigT(t, 0.0, 64, 175, '为什么迟迟没发下一代？', { fs: 58, col: C.ink, st: 0 });
        const el = svgRoot(5);
        const pAxis = eo(pg(t, 0.1, 0.8));
        const pHatch = eo(pg(t, 1.5, 0.9));

        // 时间主轴（竖屏自上而下或横向宽轴，这里采用横向宽轴+斜纹等待区）
        const axY = 760;
        el('line', { x1: 90, y1: axY, x2: 90 + 900 * pAxis, y2: axY, stroke: C.ink, 'stroke-width': 6, 'stroke-linecap': 'round' });

        // 斜纹空白等待段（6月 -> 今天）
        if (pHatch > 0) {
          el('rect', { x: 640, y: axY - 120, width: 340 * pHatch, height: 240, rx: 12, fill: 'url(#hatch)', stroke: C.dim, 'stroke-width': 2, 'stroke-dasharray': '8 6' });
          if (pHatch > 0.5) {
            txt(el, 810, axY + 168, '空白 5 个月 · 仍在等待', { fs: 28, c: C.or, fw: 900 });
          }
        }

        const nodes = [
          { x: 180, m: '2 月', title: '反蒸馏指控', col: C.or, t0: 0.5, dir: -1 },
          { x: 410, m: '4 月', title: '算力出口收紧', col: C.gr, t0: 1.0, dir: 1 },
          { x: 640, m: '6 月', title: '上一次大版本', col: C.ink, t0: 1.4, dir: -1 },
        ];
        nodes.forEach(nd => {
          const pn = eo(pg(t, nd.t0, 0.35));
          if (pn <= 0) return;
          el('circle', { cx: nd.x, cy: axY, r: 16 * pn, fill: nd.col });
          el('line', { x1: nd.x, y1: axY, x2: nd.x, y2: axY + nd.dir * 115 * pn, stroke: nd.col, 'stroke-width': 4 });
          const boxY = nd.dir < 0 ? axY - 215 : axY + 125;
          div(root, {
            left: (nd.x - 115) + 'px', top: boxY + 'px', width: '230px', padding: '14px 16px',
            borderRadius: '12px', background: '#FFFFFF', border: `3px solid ${nd.col}`,
            boxShadow: '0 14px 30px rgba(0,0,0,.1)', textAlign: 'center', opacity: pn,
            transform: `translateY(${nd.dir * -18 * (1 - pn)}px)`, zIndex: 10
          }, `<div style="font:900 24px ${EN};color:${nd.col}">${nd.m}</div><div style="font:800 28px ${ZH};color:${C.ink};margin-top:4px">${nd.title}</div>`);
        });

        caption('把时间轴画到今天，' + OR('空白段') + '就藏不住了。');
        hud(cl(t / 3.6));
      }
    },
    {
      id: 'M10',
      name: '双主角拍立得协作时间轴',
      en: 'polaroidPair',
      dur: 3.2,
      heroT: 2.5,
      tags: ['人物事件', '亮底', '对比'],
      styles: ['③ 原件+时间轴', '⑥ 纸面桌面', '② 大字压实拍'],
      when: '介绍“A 与 B 合作完成某件事”（如人类科学家 × AI、公司联手），交代分工与耗时。',
      avoid: '人物照片优先用真实新闻照 + 纯排版名牌（不露高校校徽）；AI 方用简洁文字/几何卡不画卡通小人。',
      prompt: '该镜头使用动效样例 M10（双主角拍立得协作时间轴）：浅灰网格底上两张微倾拍立得卡片左右呼应，上方配各自职责胶囊，底部一根极简时间线拉出合作天数。',
      code: `// 浅灰细网格底 + 两张微倾拍立得卡片（人类专家名牌 vs AI 模型卡）+ 职责气泡 + 底部耗时横轴`,
      render(t) {
        root.innerHTML = '';
        root.style.background = '#E3E5E9';
        div(root, {
          inset: 0,
          backgroundImage: 'linear-gradient(rgba(28,31,36,.055) 1px, transparent 1px), linear-gradient(90deg, rgba(28,31,36,.055) 1px, transparent 1px)',
          backgroundSize: '36px 36px'
        });

        const p1 = eo(pg(t, 0.1, 0.4));
        const p2 = eo(pg(t, 0.55, 0.4));
        const p3 = eo(pg(t, 1.15, 0.8));

        // 左卡：人类数学家（纯排版名牌示意，实操换真实人物新闻照）
        if (p1 > 0) {
          const c1 = div(root, {
            left: '68px', top: '340px', width: '440px', height: '540px', background: '#FFFFFF',
            borderRadius: '8px', padding: '22px 22px 74px', boxShadow: '0 26px 64px rgba(0,0,0,.18)',
            opacity: p1, transform: `rotate(-3deg) translateY(${lerp(40, 0, p1)}px)`, zIndex: 8
          });
          div(c1, { position: 'static', width: '100%', height: '100%', background: 'linear-gradient(145deg,#273142,#161B24)', borderRadius: '4px', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: '#E2E8F0' },
            `<div style="font:700 24px ${EN};color:#94A3B8;letter-spacing:3px">MATHEMATICIAN</div><div style="font:900 46px ${ZH};margin-top:12px">阿尔波格</div><div style="font:600 22px ${EN};color:${C.mint};margin-top:6px">Levent Alpöge</div>`
          );
          div(c1, { left: '22px', bottom: '18px', font: `800 26px ${ZH}`, color: C.ink }, '角色：提出核心方向');
          tagT(t, 0.35, 118, 255, '① 提出整体研究方向', { z: 12 });
        }

        // 右卡：AI 模型
        if (p2 > 0) {
          const c2 = div(root, {
            left: '568px', top: '390px', width: '440px', height: '540px', background: '#FFFFFF',
            borderRadius: '8px', padding: '22px 22px 74px', boxShadow: '0 26px 64px rgba(0,0,0,.18)',
            opacity: p2, transform: `rotate(2.6deg) translateY(${lerp(40, 0, p2)}px)`, zIndex: 9
          });
          div(c2, { position: 'static', width: '100%', height: '100%', background: `linear-gradient(145deg, ${C.or}, #B55436)`, borderRadius: '4px', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: '#FFFFFF' },
            `<div style="font:700 24px ${EN};opacity:.85;letter-spacing:3px">AI MODEL</div><div style="font:900 62px ${EN};margin-top:10px">Claude</div><div style="font:600 24px ${ZH};opacity:.9;margin-top:8px">复杂构造 · 路线探索</div>`
          );
          div(c2, { left: '22px', bottom: '18px', font: `800 26px ${ZH}`, color: C.ink }, '角色：编写与搜索证明');
          tagT(t, 0.85, 588, 295, '② 探索复杂证明路线', { z: 12 });
        }

        // 底部合作时间横轴
        if (p3 > 0) {
          const y = 1140;
          div(root, { left: '110px', top: y + 'px', width: (860 * p3) + 'px', height: '5px', background: C.ink, zIndex: 10 });
          div(root, { left: '98px', top: (y - 9) + 'px', width: '22px', height: '22px', background: C.ink, zIndex: 11 });
          div(root, { left: '96px', top: (y + 28) + 'px', font: `800 30px ${ZH}`, color: C.ink }, '10月6日');
          if (p3 > 0.85) {
            div(root, { left: '958px', top: (y - 9) + 'px', width: '22px', height: '22px', background: C.ink, zIndex: 11 });
            div(root, { right: '96px', top: (y + 28) + 'px', font: `800 30px ${ZH}`, color: C.ink }, '11月16日');
          }
          div(root, { left: '435px', top: (y - 68) + 'px', padding: '10px 30px', borderRadius: '10px', background: C.ink, font: `900 38px ${ZH}`, color: '#FFFFFF', opacity: p3, zIndex: 12 }, `${Math.max(1, Math.round(41 * p3))} 天`);
        }

        caption('人类定方向，AI 跑路线，' + OR('前后只用了 41 天') + '。');
        hud(cl(t / 3.2));
      }
    },
    {
      id: 'M11',
      name: '3D 体素爆破 → Claude 小人 + 代码海',
      en: 'sceneCodeHighway3D',
      dur: 6.0,
      heroT: 4.85,
      tags: ['3D', '原理', '暗底'],
      styles: ['⑤ 深色状态色', '⑪ 场景接力'],
      when: '开场黄金 15 秒一镜到底（Three.js + UnrealBloomPass）：体素难题被橙色流星击碎 → 反向聚合成 Claude 3D 像素小人 → 跳上翠绿 Lean 盒 → 1600 实例代码海绿波扫描拉远。',
      avoid: '文案必须自带「核心符号 + 打破动词 + 巨大数量级」；渲染时需开启浏览器 WebGL（render.py 已内置支持）。',
      prompt: '该镜头使用动效样例 M11（Three.js + UnrealBloomPass 3D 体素爆破→Claude 像素小人→代码海绿波，调用 kit3d.js 的 sceneCodeHighway3D）：HDR 过曝辉光 + 金属网格地面反光 + 1600 实例代码海绿波扫描拉远。',
      code: `sceneCodeHighway3D(t, t0);
// 内部已封装 Three.js + ACES 色调映射 + UnrealBloomPass HDR 辉光 + Claude 像素小人 + 1600 实例代码海`,
      render(t) {
        sceneCodeHighway3D(t, 0.0);
        const msg = t < 1.65 ? '卡了 167 年的难题，' + OR('黎曼猜想') + '，'
          : (t < 3.4 ? '突然被 ' + OR('Claude') + ' 击穿并接管推导，'
          : '直接转化成 ' + GN('1700 万行 Lean 代码') + '。');
        caption(msg);
        hud(cl(t / 6.0));
      }
    },
    {
      id: 'M12',
      name: '3D 冲击波 → 纸片涡流与摩天纸塔',
      en: 'scenePaperTower3D',
      dur: 4.6,
      heroT: 3.15,
      tags: ['3D', '反差辟谣', '暗底'],
      styles: ['⑤ 深色状态色', '⑪ 场景接力'],
      when: '紧接 M11 承接第二次数量级跃迁（25 万页 / 巨量数据）：白色冲击波炸出 240 张受光弯曲 3D 纸页，拔起带叠页横纹的摩天纸塔（塔尖站着 Lean 绿盒与 Claude 小人），随后黑白硬切 M02 桌台新闻。',
      avoid: '单次停留 ≤5s，结尾务必接亮底真实原件（如 M02）形成强烈明暗硬切反差。',
      prompt: '该镜头使用动效样例 M12（Three.js + UnrealBloomPass 3D 冲击波→弯曲纸页涡流→摩天叠纸塔拉远，调用 kit3d.js 的 scenePaperTower3D）：塔尖带 Lean 绿盒与 Claude 小人，结尾黑白硬切亮底新闻证据。',
      code: `scenePaperTower3D(t, t0);
// 紧接下一镜用 M02 evidenceDrop(t, ...) 做极黑→极亮硬切`,
      render(t) {
        scenePaperTower3D(t, 0.0);
        const msg = t < 1.3 ? '把这些代码全部展开成文字，'
          : '足足堆出了 ' + OR('二十五万多页') + '。';
        caption(msg);
        hud(cl(t / 4.6));
      }
    }
  ];
})();
