// 「AI来龙去脉」确定性 3D Canvas 动效引擎（零 WebGL/SwiftShader 依赖，1080x1920 @ 30fps 跨平台稳定渲染）
// 专为开场 10-20s「一镜到底 3D 空间变形」打造：体素爆破/聚合、代码海绿波扫描、纸片涡流与摩天纸塔拉远。
// 依赖 kit.js 中的 W, H, C, root, div, cl, eo, eio, pg, lerp。

(function () {
  // 确定性伪随机（保证任意帧 t 反复跳转渲染完全一致，支持局部 patch 热补丁）
  function hash32(i) {
    let x = (i | 0) ^ 0x9e3779b9;
    x = Math.imul(x ^ (x >>> 16), 0x85ebca6b);
    x = Math.imul(x ^ (x >>> 13), 0xc2b2ae35);
    return ((x ^ (x >>> 16)) >>> 0) / 4294967296;
  }

  // 3D 透视相机 + Painter Z 排序渲染器
  function createStage3D(zIndex = 4) {
    const cv = document.createElement('canvas');
    cv.width = W;
    cv.height = H;
    cv.style.position = 'absolute';
    cv.style.left = '0';
    cv.style.top = '0';
    cv.style.width = W + 'px';
    cv.style.height = H + 'px';
    cv.style.zIndex = String(zIndex);
    root.appendChild(cv);
    const ctx = cv.getContext('2d');

    const cam = {
      eye: [0, 8, 22],
      target: [0, 2, 0],
      fov: 48,
      fx: 0, fy: 0, fz: 0,
      rx: 1, ry: 0, rz: 0,
      ux: 0, uy: 1, uz: 0,
      focal: 1200,
    };

    function setCamera(eye, target, fov = 48) {
      cam.eye = eye;
      cam.target = target;
      cam.fov = fov;
      let fx = target[0] - eye[0], fy = target[1] - eye[1], fz = target[2] - eye[2];
      const fl = Math.hypot(fx, fy, fz) || 1;
      fx /= fl; fy /= fl; fz /= fl;
      // right = normalize(forward x worldUp(0,1,0))
      let rx = -fz, ry = 0, rz = fx;
      const rl = Math.hypot(rx, ry, rz) || 1;
      rx /= rl; ry /= rl; rz /= rl;
      // up = right x forward
      const ux = ry * fz - rz * fy;
      const uy = rz * fx - rx * fz;
      const uz = rx * fy - ry * fx;
      cam.fx = fx; cam.fy = fy; cam.fz = fz;
      cam.rx = rx; cam.ry = ry; cam.rz = rz;
      cam.ux = ux; cam.uy = uy; cam.uz = uz;
      cam.focal = (H * 0.5) / Math.tan((fov * Math.PI) / 360);
    }

    function project(x, y, z) {
      const dx = x - cam.eye[0], dy = y - cam.eye[1], dz = z - cam.eye[2];
      const cz = dx * cam.fx + dy * cam.fy + dz * cam.fz;
      if (cz <= 0.15) return null;
      const cx = dx * cam.rx + dy * cam.ry + dz * cam.rz;
      const cy = dx * cam.ux + dy * cam.uy + dz * cam.uz;
      const s = cam.focal / cz;
      return { sx: W * 0.5 + cx * s, sy: H * 0.5 - cy * s, z: cz, s };
    }

    function clear(bg = '#07090D') {
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, W, H);
    }

    // 无限透视 3D 地面网格（带距离雾隐）
    function drawGrid(range = 42, step = 2, y = 0, col = 'rgba(255,255,255,0.14)', fogDist = 68) {
      ctx.save();
      ctx.lineWidth = 1.2;
      for (let i = -range; i <= range; i += step) {
        const a1 = project(i, y, -range), b1 = project(i, y, range);
        if (a1 && b1) {
          const midZ = (a1.z + b1.z) * 0.5;
          const al = cl(1 - midZ / fogDist) * cl(1 - Math.abs(i) / (range * 1.05));
          if (al > 0.02) {
            ctx.strokeStyle = col;
            ctx.globalAlpha = al;
            ctx.beginPath(); ctx.moveTo(a1.sx, a1.sy); ctx.lineTo(b1.sx, b1.sy); ctx.stroke();
          }
        }
        const a2 = project(-range, y, i), b2 = project(range, y, i);
        if (a2 && b2) {
          const midZ = (a2.z + b2.z) * 0.5;
          const al = cl(1 - midZ / fogDist) * cl(1 - Math.abs(i) / (range * 1.05));
          if (al > 0.02) {
            ctx.strokeStyle = col;
            ctx.globalAlpha = al;
            ctx.beginPath(); ctx.moveTo(a2.sx, a2.sy); ctx.lineTo(b2.sx, b2.sy); ctx.stroke();
          }
        }
      }
      ctx.restore();
    }

    // 3D 地面发光扩散环（冲击波 / 雷达环 / 刻度环）
    function drawRing(cx, y, cz, radius, col, o = {}) {
      const segs = o.segs || 64;
      ctx.save();
      if (o.glow) {
        ctx.shadowColor = col;
        ctx.shadowBlur = o.glow;
      }
      ctx.strokeStyle = col;
      ctx.lineWidth = o.lw || 3;
      ctx.globalAlpha = o.alpha === undefined ? 0.85 : o.alpha;
      ctx.beginPath();
      let started = false;
      for (let i = 0; i <= segs; i++) {
        const ang = (i / segs) * Math.PI * 2;
        const p = project(cx + Math.cos(ang) * radius, y, cz + Math.sin(ang) * radius);
        if (!p) { started = false; continue; }
        if (!started) { ctx.moveTo(p.sx, p.sy); started = true; }
        else ctx.lineTo(p.sx, p.sy);
      }
      ctx.stroke();
      ctx.restore();
    }

    // 队列绘制列表（按深度从远到近排序后批量绘制）
    const queue = [];

    function shadeHex(hex, mul) {
      const h = hex.replace('#', '');
      const r = cl(Math.round(parseInt(h.slice(0, 2), 16) * mul), 0, 255);
      const g = cl(Math.round(parseInt(h.slice(2, 4), 16) * mul), 0, 255);
      const b = cl(Math.round(parseInt(h.slice(4, 6), 16) * mul), 0, 255);
      return `rgb(${r},${g},${b})`;
    }

    // 加入一个 3D 长方体（支持实心面着色、线框发光、Bloom 辉光、距离雾隐）
    function addBox(cx, cy, cz, sx, sy, sz, col, o = {}) {
      const pc = project(cx, cy, cz);
      if (!pc) return;
      const hx = sx * 0.5, hy = sy * 0.5, hz = sz * 0.5;
      const verts = [
        [cx - hx, cy - hy, cz - hz], [cx + hx, cy - hy, cz - hz],
        [cx + hx, cy + hy, cz - hz], [cx - hx, cy + hy, cz - hz],
        [cx - hx, cy - hy, cz + hz], [cx + hx, cy - hy, cz + hz],
        [cx + hx, cy + hy, cz + hz], [cx - hx, cy + hy, cz + hz],
      ];
      const proj = verts.map(v => project(v[0], v[1], v[2]));
      if (proj.some(p => !p)) return;
      const fog = o.fogDist ? cl(1 - pc.z / o.fogDist) : 1;
      const alpha = (o.alpha === undefined ? 1 : o.alpha) * fog;
      if (alpha <= 0.02) return;

      queue.push({
        z: pc.z,
        draw() {
          ctx.save();
          ctx.globalAlpha = alpha;
          if (o.glow) {
            ctx.shadowColor = o.glowCol || col;
            ctx.shadowBlur = o.glow;
          }
          const faces = [
            { idx: [4, 5, 6, 7], lum: 0.92 }, // +z
            { idx: [1, 0, 3, 2], lum: 0.72 }, // -z
            { idx: [3, 2, 6, 7], lum: 1.08 }, // +y top
            { idx: [0, 1, 5, 4], lum: 0.48 }, // -y bottom
            { idx: [5, 1, 2, 6], lum: 0.80 }, // +x right
            { idx: [0, 4, 7, 3], lum: 0.62 }, // -x left
          ];
          const fill = o.wire ? (o.fillAlpha ? col : null) : col;
          faces.forEach(f => {
            const p0 = proj[f.idx[0]], p1 = proj[f.idx[1]], p2 = proj[f.idx[2]], p3 = proj[f.idx[3]];
            // 2D 屏幕法向背面剔除（实心时剔除背面，线框半透明全部绘制）
            const cross = (p1.sx - p0.sx) * (p2.sy - p0.sy) - (p1.sy - p0.sy) * (p2.sx - p0.sx);
            if (!o.wire && cross > 0) return;
            ctx.beginPath();
            ctx.moveTo(p0.sx, p0.sy); ctx.lineTo(p1.sx, p1.sy);
            ctx.lineTo(p2.sx, p2.sy); ctx.lineTo(p3.sx, p3.sy);
            ctx.closePath();
            if (fill) {
              ctx.fillStyle = o.emissive ? col : shadeHex(col, f.lum);
              if (o.wire && o.fillAlpha) {
                ctx.save(); ctx.globalAlpha = alpha * o.fillAlpha; ctx.fill(); ctx.restore();
              } else {
                ctx.fill();
              }
            }
            if (o.wire || o.stroke) {
              ctx.strokeStyle = o.stroke || col;
              ctx.lineWidth = o.lw || 2;
              ctx.stroke();
            }
          });
          ctx.restore();
        }
      });
    }

    // 加入一张任意姿态的 3D 平面纸片（支持自转与倾斜，适合 25 万页纸片涡流）
    function addPaperQuad(cx, cy, cz, w, h, rotY, rotX, col = '#F4F6F9', alpha = 0.95) {
      const pc = project(cx, cy, cz);
      if (!pc) return;
      const cy1 = Math.cos(rotY), sy1 = Math.sin(rotY);
      const cx1 = Math.cos(rotX), sx1 = Math.sin(rotX);
      const hw = w * 0.5, hh = h * 0.5;
      const corners = [[-hw, -hh, 0], [hw, -hh, 0], [hw, hh, 0], [-hw, hh, 0]].map(([lx, ly, lz]) => {
        const y1 = ly * cx1 - lz * sx1, z1 = ly * sx1 + lz * cx1;
        const x2 = lx * cy1 + z1 * sy1, z2 = -lx * sy1 + z1 * cy1;
        return project(cx + x2, cy + y1, cz + z2);
      });
      if (corners.some(p => !p)) return;
      queue.push({
        z: pc.z,
        draw() {
          ctx.save();
          ctx.globalAlpha = alpha;
          ctx.fillStyle = col;
          ctx.beginPath();
          ctx.moveTo(corners[0].sx, corners[0].sy);
          ctx.lineTo(corners[1].sx, corners[1].sy);
          ctx.lineTo(corners[2].sx, corners[2].sy);
          ctx.lineTo(corners[3].sx, corners[3].sy);
          ctx.closePath();
          ctx.fill();
          ctx.strokeStyle = 'rgba(0,0,0,0.12)';
          ctx.lineWidth = 1;
          ctx.stroke();
          ctx.restore();
        }
      });
    }

    // 发光能量光晕球（用于流星拖尾与核心高光）
    function drawOrb(x, y, z, rWorld, col, alpha = 0.9) {
      const p = project(x, y, z);
      if (!p) return;
      const r = Math.max(4, rWorld * p.s);
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      ctx.globalAlpha = alpha;
      const g = ctx.createRadialGradient(p.sx, p.sy, 0, p.sx, p.sy, r);
      g.addColorStop(0, '#FFFFFF');
      g.addColorStop(0.28, col);
      g.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.arc(p.sx, p.sy, r, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    }

    function flush() {
      queue.sort((a, b) => b.z - a.z);
      for (let i = 0; i < queue.length; i++) queue[i].draw();
      queue.length = 0;
    }

    return { cv, ctx, setCamera, project, clear, drawGrid, drawRing, addBox, addPaperQuad, drawOrb, flush };
  }

  // 把 2D 字符点阵掩码转换为 3D 体素点坐标（方便把 ζ / AI / $ 任意符号体素化）
  const ZETA_MASK = [
    '..#####..',
    '.....##..',
    '....##...',
    '...##....',
    '..##.....',
    '..##.....',
    '...###...',
    '.....##..',
    '......##.',
    '.....##..',
    '...###...',
    '....#....',
  ];

  function maskToVoxels(mask, cellSize = 0.56, baseY = 1.2) {
    const rows = mask.length, cols = mask[0].length;
    const pts = [];
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        if (mask[r][c] === '#') {
          pts.push({
            x: (c - (cols - 1) * 0.5) * cellSize,
            y: baseY + (rows - 1 - r) * cellSize,
            z: 0,
          });
        }
      }
    }
    return pts;
  }

  // ============================================================================
  // 场景 A（M11）：3D 体素难题被击碎 → 聚合成 AI 核心 → 绿盒升起 + 代码海绿波扫描
  // 纯函数 sceneCodeHighway3D(t, t0, o) —— 约 6.0 秒完整一镜到底
  // ============================================================================
  function sceneCodeHighway3D(t, t0 = 0, o = {}) {
    const lt = Math.max(0, t - t0);
    const colAI = o.colAI || C.amber;
    const colVer = o.colVer || C.mint;
    const mask = o.mask || ZETA_MASK;
    const st = createStage3D(o.z || 4);

    // 摄像机轨道：0~2.0s 低机位仰视体素巨物 -> 2.0~3.4s 俯视爆破聚合 -> 3.4~6.0s 宏大拉远俯瞰代码海
    const pImpact = cl((lt - 1.6) / 0.6);
    const pPull = eio(cl((lt - 3.2) / 2.6));
    const eye = [
      lerp(lerp(-3.5, 2.0, eo(cl(lt / 2.0))), -8.5, pPull),
      lerp(lerp(4.2, 6.2, pImpact), 19.5, pPull),
      lerp(lerp(15.5, 13.5, pImpact), 29.0, pPull),
    ];
    const target = [
      lerp(0, 0, pPull),
      lerp(lerp(4.2, 2.2, pImpact), 1.4, pPull),
      lerp(0, -4.5, pPull),
    ];
    st.setCamera(eye, target, lerp(46, 52, pPull));
    st.clear('#07090D');

    // 底部氛围光 + 无限 3D 网格
    const gBg = st.ctx.createRadialGradient(W * 0.5, H * 0.56, 40, W * 0.5, H * 0.56, 760);
    gBg.addColorStop(0, lt > 3.0 ? `${colVer}1C` : `${colAI}16`);
    gBg.addColorStop(1, 'rgba(0,0,0,0)');
    st.ctx.fillStyle = gBg;
    st.ctx.fillRect(0, 0, W, H);
    st.drawGrid(44, 2.2, 0, 'rgba(255,255,255,0.13)', 72);

    // 1. 底部 167 年刻度圆环（随撞击逐渐淡出）
    const ringAlpha = cl(eo(cl(lt / 0.7)) * (1 - cl((lt - 2.6) / 0.8)));
    if (ringAlpha > 0.02) {
      st.drawRing(0, 0.05, 0, 4.6, '#E2E8F0', { lw: 2.5, alpha: ringAlpha * 0.75, glow: 14 });
      for (let k = 0; k < 28; k++) {
        const ang = (k / 28) * Math.PI * 2;
        const hBar = 0.4 + hash32(k + 11) * 0.9;
        st.addBox(Math.cos(ang) * 4.6, hBar * 0.5, Math.sin(ang) * 4.6, 0.18, hBar, 0.18, '#CBD5E1', { alpha: ringAlpha * 0.85 });
      }
    }

    // 2. 橙色流星飞入撞击（1.1s ~ 1.75s）
    if (lt >= 1.05 && lt <= 1.85) {
      const mp = eo(cl((lt - 1.05) / 0.65));
      const mx = lerp(13, 0, mp), my = lerp(11.5, 4.2, mp), mz = lerp(-6, 0, mp);
      for (let tr = 0; tr < 6; tr++) {
        const tp = cl(mp - tr * 0.055);
        st.drawOrb(lerp(13, 0, tp), lerp(11.5, 4.2, tp), lerp(-6, 0, tp), 0.75 - tr * 0.1, colAI, 0.85 - tr * 0.13);
      }
      st.addBox(mx, my, mz, 0.7, 0.7, 0.7, colAI, { emissive: true, glow: 28 });
    }

    // 3. 体素雕塑 -> 物理爆破（白残骸落地，橙方块反向聚合成 3D 几何 AI 核心）
    const voxels = maskToVoxels(mask, 0.58, 1.4);
    const tBoom = 1.70;
    const tMorph = 2.25;
    const pMorph = eio(cl((lt - tMorph) / 0.85));
    const coreRise = eo(cl((lt - 3.15) / 0.55)) * 2.15; // 升到绿色 Lean 盒顶部

    voxels.forEach((v, idx) => {
      const isOrange = idx % 2 === 0;
      const enter = eo(cl((lt - hash32(idx) * 0.45) / 0.45));
      if (enter <= 0) return;

      let x = v.x, y = v.y, z = v.z;
      let sz = 0.54 * enter;
      let col = '#F8FAFC';
      let glow = 16;

      if (lt >= tBoom) {
        const dt = lt - tBoom;
        // 确定性爆破速度与重力落地弹跳
        const vx = (isOrange ? 1.8 : -2.6) + (hash32(idx * 3 + 1) - 0.5) * 7.5;
        const vy = 2.8 + hash32(idx * 3 + 2) * 5.2;
        const vz = (hash32(idx * 3 + 3) - 0.5) * 6.5;
        let bx = v.x + vx * Math.min(dt, 1.6);
        let bz = v.z + vz * Math.min(dt, 1.6);
        let by = v.y + vy * dt - 0.5 * 14.5 * dt * dt;
        if (by < 0.28) {
          // 落地静止残骸
          by = 0.28;
          const tLand = (vy + Math.sqrt(vy * vy + 2 * 14.5 * Math.max(0, v.y - 0.28))) / 14.5;
          const tStop = Math.min(dt, tLand + 0.25);
          bx = v.x + vx * tStop;
          bz = v.z + vz * tStop;
        }

        if (isOrange) {
          col = colAI;
          glow = 24;
          // 反向聚合为 3x3x2 几何 AI 棱柱核心（无卡通小人，硬核极简！）
          const gi = Math.floor(idx / 2);
          const gx = ((gi % 3) - 1) * 0.62;
          const gy = 0.95 + (Math.floor(gi / 3) % 3) * 0.62 + coreRise;
          const gz = ((Math.floor(gi / 9) % 2) - 0.5) * 0.62;
          x = lerp(bx, gx, pMorph);
          y = lerp(by, gy, pMorph);
          z = lerp(bz, gz, pMorph);
          sz = lerp(0.54, 0.58, pMorph);
        } else {
          // 白色残骸留在地面左侧，证明一镜到底
          x = bx; y = by; z = bz;
          col = '#94A3B8';
          glow = 0;
          sz = 0.46;
        }
      } else if (lt > 1.55) {
        // 撞击前瞬间被橙光染红
        col = colAI;
        glow = 26;
      }

      st.addBox(x, y, z, sz, sz, sz, col, { emissive: col !== '#94A3B8', glow, fogDist: 70 });
    });

    // 4. 翠绿 Lean 验证盒升起（3.0s 起）+ 底部绿环
    if (lt >= 2.95) {
      const pBox = eo(cl((lt - 2.95) / 0.55));
      const boxY = lerp(-1.2, 1.1, pBox);
      st.drawRing(0, 0.06, 0, lerp(1.0, 3.8, pBox), colVer, { lw: 3, alpha: 0.75, glow: 18 });
      st.addBox(0, boxY, 0, 2.2, 2.2, 2.2, colVer, { wire: true, fillAlpha: 0.22, lw: 3.2, glow: 26, glowCol: colVer });
    }

    // 5. 1700 万行代码平原展开 + 翠绿扫描光波（3.4s ~ 6.0s）
    if (lt >= 3.35) {
      const pCode = eo(cl((lt - 3.35) / 1.1));
      const sweepR = eo(cl((lt - 4.1) / 1.7)) * 42;
      if (sweepR > 0.5 && sweepR < 41) {
        st.drawRing(0, 0.1, 0, sweepR, colVer, { lw: 5, alpha: cl(1 - sweepR / 42) * 0.9, glow: 28 });
      }
      const cols = 10, rows = 30;
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const cx = (c - (cols - 1) * 0.5) * 3.8;
          const cz = (r - rows * 0.48) * 1.75;
          const dist = Math.hypot(cx, cz);
          if (dist < 2.6 || dist > 40 * pCode) continue;
          const seed = r * 31 + c * 17;
          const barW = 1.3 + hash32(seed) * 2.1;
          const swept = dist < sweepR;
          const barCol = swept ? colVer : (hash32(seed + 5) > 0.65 ? colAI : '#E2E8F0');
          const al = cl(1 - dist / 42) * (swept ? 0.95 : 0.72);
          st.addBox(cx, 0.08, cz, barW, 0.12, 0.55, barCol, { emissive: true, alpha: al, glow: swept ? 16 : 6, fogDist: 68 });
        }
      }
    }

    st.flush();
    return st;
  }

  // ============================================================================
  // 场景 B（M12）：白色冲击波 → 3D 纸片龙卷风 → 25 万页摩天纸塔尺度拉远
  // 纯函数 scenePaperTower3D(t, t0, o) —— 约 4.6 秒，结尾适合黑白硬切 M02 桌台证据
  // ============================================================================
  function scenePaperTower3D(t, t0 = 0, o = {}) {
    const lt = Math.max(0, t - t0);
    const colAI = o.colAI || C.amber;
    const colVer = o.colVer || C.mint;
    const st = createStage3D(o.z || 4);

    // 摄像机先近景展示冲击波与绿盒，随后随纸塔拔地而起同步指数拉远到百米高空，最后推回塔尖
    const pShock = eo(cl(lt / 0.85));
    const pZoomOut = eio(cl((lt - 0.75) / 2.55));
    const pPushTip = eio(cl((lt - 3.6) / 0.95));

    const eye = [
      lerp(lerp(-3.5, -14.0, pZoomOut), -2.5, pPushTip),
      lerp(lerp(7.2, 24.5, pZoomOut), 36.5, pPushTip),
      lerp(lerp(13.5, 56.0, pZoomOut), 16.0, pPushTip),
    ];
    const target = [
      0,
      lerp(lerp(2.2, 17.5, pZoomOut), 33.0, pPushTip),
      0,
    ];
    st.setCamera(eye, target, lerp(48, 54, pZoomOut));
    st.clear('#06080B');
    st.drawGrid(60, 3.0, 0, 'rgba(255,255,255,0.11)', 110);

    // 1. 白色冲击波扩散环（0~1.8s）
    if (lt < 1.8) {
      const r = 1.2 + pShock * 28;
      st.drawRing(0, 0.12, 0, r, '#FFFFFF', { lw: 8 * (1 - lt / 1.8), alpha: cl(1 - lt / 1.7), glow: 34 });
    }

    // 2. 多座冲天白纸塔（0.75s 冲击波扩散后拔地而起，保证开头先看清绿盒与冲击波）
    const towers = [
      { x: 0, z: 0, w: 2.3, maxH: 32.0, delay: 0.0 },
      { x: -12, z: -8, w: 1.9, maxH: 20.0, delay: 0.2 },
      { x: 13, z: -10, w: 2.0, maxH: 23.0, delay: 0.3 },
      { x: -16, z: 7, w: 1.6, maxH: 13.5, delay: 0.4 },
      { x: 15, z: 8, w: 1.7, maxH: 16.5, delay: 0.45 },
    ];
    let mainTopY = 0.0;
    towers.forEach((tw, idx) => {
      const h = tw.maxH * eo(cl((lt - 0.78 - tw.delay) / 2.25));
      if (idx === 0) mainTopY = h;
      if (h > 0.15) {
        st.addBox(tw.x, h * 0.5, tw.z, tw.w, h, tw.w, '#E8ECF2', { fogDist: 120 });
      }
    });

    // 3. 站在主纸塔尖上的翠绿 Lean 盒 + 橙色 AI 核心
    st.addBox(0, mainTopY + 1.1, 0, 2.2, 2.2, 2.2, colVer, { wire: true, fillAlpha: 0.28, lw: 3, glow: 24, glowCol: colVer });
    st.addBox(0, mainTopY + 2.75, 0, 1.35, 1.35, 1.35, colAI, { emissive: true, glow: 26 });

    // 4. 110 张 3D 翻飞白纸片涡流（绕主塔旋转上升）
    const pSwirl = cl((lt - 0.25) / 3.8);
    if (pSwirl > 0) {
      for (let i = 0; i < 110; i++) {
        const s1 = hash32(i * 7 + 1), s2 = hash32(i * 7 + 2), s3 = hash32(i * 7 + 3);
        const rad = 2.6 + s1 * 22 * eo(cl(lt / 1.8));
        const ang = s2 * Math.PI * 2 + lt * (1.2 + s3 * 1.4);
        const py = ((s3 * 36 + lt * (7.5 + s1 * 6)) % 42);
        const px = Math.cos(ang) * rad;
        const pz = Math.sin(ang) * rad;
        const shade = s1 > 0.5 ? '#FFFFFF' : '#CBD5E1';
        st.addPaperQuad(px, py, pz, 1.25, 1.65, ang * 1.6, lt * 2.4 + i, shade, cl(1 - rad / 36) * 0.92);
      }
    }

    st.flush();
    return st;
  }

  window.createStage3D = createStage3D;
  window.maskToVoxels = maskToVoxels;
  window.ZETA_MASK = ZETA_MASK;
  window.sceneCodeHighway3D = sceneCodeHighway3D;
  window.scenePaperTower3D = scenePaperTower3D;
})();
