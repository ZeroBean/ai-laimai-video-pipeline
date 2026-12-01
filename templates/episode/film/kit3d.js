// 「AI来龙去脉」电影级 Three.js + UnrealBloomPass 3D 动效引擎（1080x1920 @ 30fps 确定性纯函数）
// 特性：HDR 过曝辉光（Bloom）、实时金属粗糙地面反光、真实 3D 体素爆破/反向聚合成 Claude 像素小人、
//       1600 实例代码平原绿波扫描、弯曲 3D 纸页涡流与摩天纸塔拉远。
// 需先加载 vendor/three/{three.min.js,CopyShader.js,LuminosityHighPassShader.js,Pass.js,ShaderPass.js,RenderPass.js,EffectComposer.js,UnrealBloomPass.js}

(function () {
  function hash32(i) {
    let x = (i | 0) ^ 0x9e3779b9;
    x = Math.imul(x ^ (x >>> 16), 0x85ebca6b);
    x = Math.imul(x ^ (x >>> 13), 0xc2b2ae35);
    return ((x ^ (x >>> 16)) >>> 0) / 4294967296;
  }

  // 程序化生成高对比度细网格地板贴图（配合 MeshStandardMaterial 呈现真实地面点光源反射）
  function makeGridTexture() {
    const c = document.createElement('canvas');
    c.width = 256; c.height = 256;
    const g = c.getContext('2d');
    g.fillStyle = '#080A0F';
    g.fillRect(0, 0, 256, 256);
    g.strokeStyle = 'rgba(210,224,245,0.22)';
    g.lineWidth = 2;
    g.strokeRect(1, 1, 254, 254);
    g.strokeStyle = 'rgba(210,224,245,0.08)';
    g.lineWidth = 1;
    g.beginPath();
    g.moveTo(128, 0); g.lineTo(128, 256);
    g.moveTo(0, 128); g.lineTo(256, 128);
    g.stroke();
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(90, 90);
    tex.anisotropy = 8;
    return tex;
  }

  // 程序化生成“叠纸侧面横纹”贴图（让 25 万页白纸塔有真实的书页层叠质感）
  function makePaperTowerTexture() {
    const c = document.createElement('canvas');
    c.width = 64; c.height = 256;
    const g = c.getContext('2d');
    g.fillStyle = '#EAEFF6';
    g.fillRect(0, 0, 64, 256);
    for (let y = 0; y < 256; y += 3) {
      g.fillStyle = (y % 9 === 0) ? 'rgba(90,104,126,0.22)' : 'rgba(120,136,160,0.10)';
      g.fillRect(0, y, 64, 1);
    }
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(1, 14);
    return tex;
  }

  // 构建带微妙弧度弯曲的 3D 纸张几何体
  function makeCurvedPaperGeo(w = 1.2, h = 1.65) {
    const geo = new THREE.PlaneGeometry(w, h, 4, 4);
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), y = pos.getY(i);
      pos.setZ(i, Math.sin(x * 2.2) * 0.14 + Math.cos(y * 1.6) * 0.08);
    }
    geo.computeVertexNormals();
    return geo;
  }

  // 标志性 3D 黎曼 ζ 体素掩码（14 行 × 9 列，线条更饱满有雕塑感）
  const ZETA_MASK = [
    '..######.',
    '..######.',
    '.....###.',
    '....###..',
    '...###...',
    '..###....',
    '..###....',
    '...####..',
    '.....###.',
    '......###',
    '.....###.',
    '...####..',
    '....##...',
    '....##...',
  ];

  // 标志性 Claude Code 像素小人 3D 体素布局（宽机身 + 两侧小短手 + 底部 4 条短腿 + 双眼位置）
  function buildClaudeTargetVoxels(cell = 0.34) {
    // 11 宽 × 7 高正面轮廓（'#'=橙色机身，'E'=黑色眼睛）
    const mask = [
      '.#########.',
      '.#E#####E#.',
      '###########',
      '###########',
      '.#########.',
      '.#.#...#.#.',
      '.#.#...#.#.',
    ];
    const body = [];
    const eyes = [];
    const rows = mask.length, cols = mask[0].length;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const ch = mask[r][c];
        if (ch === '.') continue;
        const x = (c - (cols - 1) * 0.5) * cell;
        const y = (rows - 1 - r) * cell + cell * 0.5;
        if (ch === 'E') {
          // 前表面眼睛 + 后背橙色填充
          eyes.push({ x, y, z: cell * 0.85 });
          body.push({ x, y, z: 0 });
          body.push({ x, y, z: -cell * 0.75 });
        } else {
          // 2 层深度让小人有敦实的 3D 体块感
          body.push({ x, y, z: cell * 0.42 });
          body.push({ x, y, z: -cell * 0.42 });
        }
      }
    }
    return { body, eyes, cell };
  }

  function buildZetaVoxels(mask = ZETA_MASK, cell = 0.48, baseY = 1.0) {
    const pts = [];
    const rows = mask.length, cols = mask[0].length;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        if (mask[r][c] === '#') {
          const x = (c - (cols - 1) * 0.5) * cell;
          const y = baseY + (rows - 1 - r) * cell;
          pts.push({ x, y, z: cell * 0.28 });
          pts.push({ x, y, z: -cell * 0.28 });
        }
      }
    }
    return pts;
  }

  // 持久复用的 WebGLRenderer + EffectComposer + UnrealBloomPass（避免重复创建 WebGL 上下文）
  let SHARED_ENGINE = null;
  function getEngine() {
    if (SHARED_ENGINE) return SHARED_ENGINE;
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, preserveDrawingBuffer: true });
    renderer.setSize(W, H, false);
    renderer.setPixelRatio(1);
    // 配合 EffectComposer + HalfFloatType 保持纯正饱和色与真实 HDR Bloom，避免 sRGB 双重提亮洗白
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.outputEncoding = THREE.LinearEncoding;
    const cv = renderer.domElement;
    cv.style.position = 'absolute';
    cv.style.left = '0';
    cv.style.top = '0';
    cv.style.width = W + 'px';
    cv.style.height = H + 'px';
    cv.style.zIndex = '4';

    const rt = new THREE.WebGLRenderTarget(W, H, {
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      format: THREE.RGBAFormat,
      type: THREE.HalfFloatType,
    });
    const composer = new THREE.EffectComposer(renderer, rt);
    const renderPass = new THREE.RenderPass(new THREE.Scene(), new THREE.PerspectiveCamera(46, W / H, 0.1, 260));
    const bloomPass = new THREE.UnrealBloomPass(new THREE.Vector2(W, H), 0.88, 0.62, 0.55);
    composer.addPass(renderPass);
    composer.addPass(bloomPass);

    SHARED_ENGINE = { renderer, composer, renderPass, bloomPass, cv };
    return SHARED_ENGINE;
  }

  function attachCanvas(zIndex = 4) {
    const eng = getEngine();
    // 清理上一帧残留的字幕/HUD 等 DOM 节点，同时保留持久 WebGL canvas 避免重复创建上下文
    for (let i = root.childNodes.length - 1; i >= 0; i--) {
      if (root.childNodes[i] !== eng.cv) root.removeChild(root.childNodes[i]);
    }
    eng.cv.style.zIndex = String(zIndex);
    if (eng.cv.parentNode !== root) {
      root.appendChild(eng.cv);
    }
    return eng;
  }

  // 构造发光线框 Lean 绿盒（实体半透明内芯 + HDR 翠绿发光边框）
  function createLeanBoxGroup() {
    const grp = new THREE.Group();
    const inner = new THREE.Mesh(
      new THREE.BoxGeometry(2.5, 2.5, 2.5),
      new THREE.MeshStandardMaterial({
        color: 0x093a27,
        emissive: new THREE.Color(0.06, 0.65, 0.36),
        roughness: 0.2,
        metalness: 0.2,
        transparent: true,
        opacity: 0.62,
      })
    );
    grp.add(inner);
    // 用 12 根细长棱柱画加粗 HDR 翠绿发光边框（WebGL linewidth 恒为 1，棱柱边才有粗霓虹质感！）
    const edgeMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(0.08, 1.65, 0.78) });
    const h = 1.26, th = 0.085;
    const edges = [
      // 4 竖边
      [h, 0, h, th, 2.58, th], [-h, 0, h, th, 2.58, th], [h, 0, -h, th, 2.58, th], [-h, 0, -h, th, 2.58, th],
      // 4 顶边
      [0, h, h, 2.58, th, th], [0, h, -h, 2.58, th, th], [h, h, 0, th, th, 2.58], [-h, h, 0, th, th, 2.58],
      // 4 底边
      [0, -h, h, 2.58, th, th], [0, -h, -h, 2.58, th, th], [h, -h, 0, th, th, 2.58], [-h, -h, 0, th, th, 2.58],
    ];
    edges.forEach(([x, y, z, sx, sy, sz]) => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), edgeMat);
      m.position.set(x, y, z);
      grp.add(m);
    });
    return grp;
  }

  // 构造独立 3D Claude 像素小人模型（用于 M12 纸塔尖端等复用场景）
  function createClaudeMascotGroup(scale = 1.0) {
    const grp = new THREE.Group();
    const { body, eyes, cell } = buildClaudeTargetVoxels(0.32 * scale);
    const bodyGeo = new THREE.BoxGeometry(cell * 0.98, cell * 0.98, cell * 0.98);
    // HDR 暖橙自发光材质：饱满 Anthropic 橙 + 暖橙 Bloom 辉光（不过曝洗白）
    const bodyMat = new THREE.MeshStandardMaterial({
      color: 0xff6a2b,
      emissive: new THREE.Color(1.55, 0.38, 0.07),
      roughness: 0.38,
      metalness: 0.05,
    });
    const inst = new THREE.InstancedMesh(bodyGeo, bodyMat, body.length);
    const dummy = new THREE.Object3D();
    body.forEach((p, i) => {
      dummy.position.set(p.x, p.y, p.z);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      inst.setMatrixAt(i, dummy.matrix);
    });
    inst.instanceMatrix.needsUpdate = true;
    grp.add(inst);

    const eyeGeo = new THREE.BoxGeometry(cell * 0.85, cell * 1.15, cell * 0.5);
    const eyeMat = new THREE.MeshBasicMaterial({ color: 0x1a0b04 });
    eyes.forEach(p => {
      const em = new THREE.Mesh(eyeGeo, eyeMat);
      em.position.set(p.x, p.y, p.z);
      grp.add(em);
    });
    return grp;
  }

  // ============================================================================
  // 场景 A（M11）：体素 ζ 巨物 + 167年圆环 → 橙色流星击碎 → 反向聚合成 Claude 像素小人
  //               → 跳上翠绿 Lean 盒 → 1600 实例代码海铺开 + 翠绿扫描光波拉远
  // ============================================================================
  let M11_STATE = null;
  function getM11Scene() {
    if (M11_STATE) return M11_STATE;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x04060a);
    scene.fog = new THREE.FogExp2(0x04060a, 0.024);

    const camera = new THREE.PerspectiveCamera(46, W / H, 0.1, 220);

    // 灯光系统：暗冷环境光 + 顶部主方向光 + 跟随 Claude 的暖橙点光 + 跟随 Lean 盒的翠绿点光
    scene.add(new THREE.AmbientLight(0x202838, 0.8));
    const dirLight = new THREE.DirectionalLight(0xcbd8f0, 0.85);
    dirLight.position.set(8, 20, 12);
    scene.add(dirLight);

    const ptOrange = new THREE.PointLight(0xff6b2b, 0, 26, 1.5);
    scene.add(ptOrange);
    const ptGreen = new THREE.PointLight(0x18f28d, 0, 34, 1.4);
    scene.add(ptGreen);
    const ptWhite = new THREE.PointLight(0xffffff, 2.2, 24, 1.6);
    ptWhite.position.set(0, 5.5, 4);
    scene.add(ptWhite);

    // 高质感微反光网格地面（较高粗糙度让点光源散成柔和氛围光斑，不刺眼过曝）
    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(220, 220),
      new THREE.MeshStandardMaterial({
        map: makeGridTexture(),
        roughness: 0.68,
        metalness: 0.18,
      })
    );
    floor.rotation.x = -Math.PI * 0.5;
    scene.add(floor);

    // 1. 底部 167 年刻度圆环 + 极简低模围观灰人
    const ringGroup = new THREE.Group();
    const ringMesh = new THREE.Mesh(
      new THREE.RingGeometry(4.55, 4.78, 72),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(1.8, 1.9, 2.1), side: THREE.DoubleSide, transparent: true, opacity: 0.85 })
    );
    ringMesh.rotation.x = -Math.PI * 0.5;
    ringMesh.position.y = 0.04;
    ringGroup.add(ringMesh);

    const tickGeo = new THREE.BoxGeometry(0.14, 1, 0.14);
    const tickMat = new THREE.MeshStandardMaterial({ color: 0xd0d8e4, emissive: new THREE.Color(0.35, 0.4, 0.48), roughness: 0.4 });
    const ticks = new THREE.InstancedMesh(tickGeo, tickMat, 36);
    const dummy = new THREE.Object3D();
    for (let i = 0; i < 36; i++) {
      const ang = (i / 36) * Math.PI * 2;
      const th = 0.45 + hash32(i + 7) * 0.95;
      dummy.position.set(Math.cos(ang) * 4.65, th * 0.5, Math.sin(ang) * 4.65);
      dummy.rotation.set(0, -ang, 0);
      dummy.scale.set(1, th, 1);
      dummy.updateMatrix();
      ticks.setMatrixAt(i, dummy.matrix);
    }
    ticks.instanceMatrix.needsUpdate = true;
    ringGroup.add(ticks);

    // 100 万美元 `$` 硬币模型（右侧落地）
    const coin = new THREE.Mesh(
      new THREE.CylinderGeometry(1.05, 1.05, 0.24, 32),
      new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: new THREE.Color(1.4, 1.45, 1.55), roughness: 0.25, metalness: 0.3 })
    );
    coin.rotation.x = Math.PI * 0.5;
    coin.rotation.z = 0.25;
    coin.position.set(3.4, 1.05, 1.2);
    ringGroup.add(coin);
    scene.add(ringGroup);

    // 2. 橙色体素流星 + 拖尾光点
    const cometGroup = new THREE.Group();
    const cometCore = new THREE.Mesh(
      new THREE.BoxGeometry(0.65, 0.65, 0.65),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(3.2, 1.15, 0.35) })
    );
    cometGroup.add(cometCore);
    const cometTrails = [];
    for (let i = 0; i < 12; i++) {
      const s = 0.52 * (1 - i / 13);
      const tm = new THREE.Mesh(
        new THREE.BoxGeometry(s, s, s),
        new THREE.MeshBasicMaterial({ color: new THREE.Color(2.6 - i * 0.14, 0.85 - i * 0.05, 0.22), transparent: true, opacity: 0.9 - i * 0.07 })
      );
      cometGroup.add(tm);
      cometTrails.push(tm);
    }
    scene.add(cometGroup);

    // 3. 体素主系统：ζ 的所有体素 + 额外补足到 Claude 像素小人所需的全部橙色体素 + 灰色残骸体素
    const zetaPts = buildZetaVoxels(ZETA_MASK, 0.46, 0.9);
    const claudeDef = buildClaudeTargetVoxels(0.32);
    const orangeCount = claudeDef.body.length;       // 精确拼出完整 Claude 小人
    const debrisCount = Math.max(55, zetaPts.length - Math.floor(zetaPts.length * 0.55));
    const totalVoxels = orangeCount + debrisCount;

    const voxGeo = new THREE.BoxGeometry(1, 1, 1);
    // 使用 MeshBasicMaterial + instanceColor（支持 HDR > 1.0 真正触发 UnrealBloomPass 过曝白芯！）
    const voxMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
    const voxMesh = new THREE.InstancedMesh(voxGeo, voxMat, totalVoxels);
    voxMesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(totalVoxels * 3), 3);
    scene.add(voxMesh);

    // 预生成每颗体素的起点（ζ 雕塑位置）、爆破速度、旋转轴、终点（Claude 小人位置或地面灰残骸）
    const voxelData = [];
    for (let i = 0; i < totalVoxels; i++) {
      const src = zetaPts[i % zetaPts.length];
      const isOrange = i < orangeCount;
      const dst = isOrange ? claudeDef.body[i] : null;
      voxelData.push({
        isOrange,
        sx: src.x + (hash32(i * 5 + 1) - 0.5) * 0.06,
        sy: src.y + (hash32(i * 5 + 2) - 0.5) * 0.06,
        sz: src.z + (hash32(i * 5 + 3) - 0.5) * 0.06,
        vx: (isOrange ? 2.2 : -3.4) + (hash32(i * 7 + 1) - 0.5) * 8.5,
        vy: 3.4 + hash32(i * 7 + 2) * 6.5,
        vz: (hash32(i * 7 + 3) - 0.5) * 7.5,
        rx: (hash32(i * 9 + 1) - 0.5) * 10,
        ry: (hash32(i * 9 + 2) - 0.5) * 10,
        rz: (hash32(i * 9 + 3) - 0.5) * 10,
        dst,
        seed: hash32(i * 13 + 3),
      });
    }

    // Claude 像素小人的两只纯黑眼睛（成型后淡入）
    const eyeGroup = new THREE.Group();
    const eyeGeo = new THREE.BoxGeometry(claudeDef.cell * 0.85, claudeDef.cell * 1.15, claudeDef.cell * 0.55);
    const eyeMat = new THREE.MeshBasicMaterial({ color: 0x160903 });
    claudeDef.eyes.forEach(p => {
      const e = new THREE.Mesh(eyeGeo, eyeMat);
      e.position.set(p.x, p.y, p.z);
      eyeGroup.add(e);
    });
    scene.add(eyeGroup);

    // 4. 翠绿 Lean 发光线框盒 + 地面雷达绿环
    const leanBox = createLeanBoxGroup();
    scene.add(leanBox);

    const greenRing = new THREE.Mesh(
      new THREE.RingGeometry(2.8, 3.02, 72),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(0.25, 2.4, 1.3), side: THREE.DoubleSide, transparent: true, opacity: 0 })
    );
    greenRing.rotation.x = -Math.PI * 0.5;
    greenRing.position.y = 0.05;
    scene.add(greenRing);

    const sweepRing = new THREE.Mesh(
      new THREE.RingGeometry(0.85, 1.0, 96),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(0.3, 2.8, 1.45), side: THREE.DoubleSide, transparent: true, opacity: 0 })
    );
    sweepRing.rotation.x = -Math.PI * 0.5;
    sweepRing.position.y = 0.08;
    scene.add(sweepRing);

    // 5. 高密度 1600 实例 3D 代码平原（16 列 × 100 行，覆盖全视野）
    const codeCols = 16, codeRows = 96;
    const codeItems = [];
    for (let r = 0; r < codeRows; r++) {
      for (let c = 0; c < codeCols; c++) {
        const cx = (c - (codeCols - 1) * 0.5) * 3.2 + (hash32(r * 37 + c) - 0.5) * 0.5;
        const cz = (r - codeRows * 0.55) * 0.92;
        const dist = Math.hypot(cx, cz);
        if (dist < 2.6 || dist > 56) continue;
        const sd = r * 43 + c * 19;
        const bw = 0.55 + hash32(sd) * 1.95;
        const tone = hash32(sd + 9);
        const baseCol = tone > 0.78 ? new THREE.Color(1.15, 0.36, 0.10)
          : (tone > 0.52 ? new THREE.Color(0.18, 0.62, 0.85) : new THREE.Color(0.58, 0.64, 0.72));
        codeItems.push({ cx, cz, dist, bw, baseCol, sd });
      }
    }
    const codeGeo = new THREE.BoxGeometry(1, 0.06, 0.28);
    const codeMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
    const codeMesh = new THREE.InstancedMesh(codeGeo, codeMat, codeItems.length);
    codeMesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(codeItems.length * 3), 3);
    scene.add(codeMesh);

    M11_STATE = {
      scene, camera, ptOrange, ptGreen, ptWhite,
      ringGroup, coin, cometGroup, cometCore, cometTrails,
      voxMesh, voxelData, claudeDef, eyeGroup,
      leanBox, greenRing, sweepRing,
      codeMesh, codeItems, dummy,
    };
    return M11_STATE;
  }

  function sceneCodeHighway3D(t, t0 = 0, o = {}) {
    const lt = Math.max(0, t - t0);
    const eng = attachCanvas(o.z || 4);
    const S = getM11Scene();
    const dummy = S.dummy;

    // 摄像机轨道：0~1.7s 低角度仰视巨型 ζ -> 1.7~3.3s 贴地平视爆破与 Claude 像素小人聚合 -> 3.3~6.0s 宏大拉远俯瞰 1600 条代码海
    const pHit = eio(cl((lt - 1.55) / 0.75));
    const pJump = eio(cl((lt - 3.0) / 0.65));
    const pPull = eio(cl((lt - 3.55) / 2.35));

    const ex = lerp(lerp(lerp(-3.2, 2.2, eo(cl(lt / 1.6))), 3.4, pJump), -6.5, pPull);
    const ey = lerp(lerp(lerp(3.8, 4.4, pHit), 5.4, pJump), 22.0, pPull);
    const ez = lerp(lerp(lerp(13.5, 11.0, pHit), 11.8, pJump), 28.0, pPull);
    S.camera.position.set(ex, ey, ez);

    const ty = lerp(lerp(3.9, 1.8, pHit), 2.5, pJump);
    const tz = lerp(0, -6.0, pPull);
    S.camera.lookAt(0, lerp(ty, 1.0, pPull), tz);

    // 1. 圆环与硬币
    const ringFade = cl(eo(cl(lt / 0.6)) * (1 - cl((lt - 2.35) / 0.7)));
    S.ringGroup.visible = ringFade > 0.01;
    S.ringGroup.scale.setScalar(lerp(0.75, 1.0, eo(cl(lt / 0.75))));
    // 硬币从高空砸落弹跳
    const pCoin = eo(cl((lt - 0.4) / 0.65));
    S.coin.position.y = lerp(11.0, 1.05, pCoin);
    S.coin.rotation.y = lt * 2.2;

    // 2. 橙色流星（1.05s ~ 1.75s）
    const cometOn = lt >= 1.0 && lt <= 1.78;
    S.cometGroup.visible = cometOn;
    if (cometOn) {
      const mp = eo(cl((lt - 1.0) / 0.68));
      const mx = lerp(14, 0, mp), my = lerp(11, 3.8, mp), mz = lerp(-5, 0, mp);
      S.cometCore.position.set(mx, my, mz);
      S.cometTrails.forEach((tm, idx) => {
        const tp = cl(mp - (idx + 1) * 0.036);
        tm.position.set(lerp(14, 0, tp), lerp(11, 3.8, tp), lerp(-5, 0, tp));
      });
    }

    // 3. 体素主系统（ζ 聚合 -> 染橙 -> 物理爆破 -> 橙方块反向聚合成 Claude 小人 -> 跳上 Lean 绿盒）
    const tBoom = 1.66;
    const tMorph = 2.15;
    const pMorph = eio(cl((lt - tMorph) / 0.72));
    const pHop = cl((lt - 2.86) / 0.56);
    const hopY = eo(pHop) * 2.52 + Math.sin(pHop * Math.PI) * 1.65; // 先起跳再由绿盒稳稳接住，零穿模
    const hopSq = pHop > 0 && pHop < 1 ? 1 + Math.sin(pHop * Math.PI) * 0.14 : 1;

    const cWhiteHDR = new THREE.Color(1.45, 1.50, 1.58);
    const cOrangeHDR = new THREE.Color(1.85, 0.55, 0.14);
    const cDebris = new THREE.Color(0.24, 0.27, 0.32);
    const tmpCol = new THREE.Color();

    for (let i = 0; i < S.voxelData.length; i++) {
      const d = S.voxelData[i];
      let x = d.sx, y = d.sy, z = d.sz;
      let rx = 0, ry = 0, rz = 0;
      let scX = 0.45, scY = 0.45, scZ = 0.45;

      if (lt < tBoom) {
        // 入场由顶部粒子汇聚成 ζ
        const ent = eo(cl((lt - d.seed * 0.38) / 0.42));
        if (ent <= 0.001) {
          scX = scY = scZ = 0;
        } else {
          y += (1 - ent) * 2.4;
          scX = scY = scZ = 0.45 * ent;
        }
        if (lt > 1.50) {
          tmpCol.copy(cWhiteHDR).lerp(cOrangeHDR, cl((lt - 1.50) / 0.15));
        } else {
          tmpCol.copy(cWhiteHDR);
        }
      } else {
        const dt = lt - tBoom;
        // 确定性重力抛物线 + 落地微弹跳
        const gAcc = 16.5;
        let by = d.sy + d.vy * dt - 0.5 * gAcc * dt * dt;
        const tLand = (d.vy + Math.sqrt(d.vy * d.vy + 2 * gAcc * Math.max(0, d.sy - 0.22))) / gAcc;
        let bx, bz;
        if (dt > tLand) {
          const dt2 = dt - tLand;
          const bVy = Math.abs(d.vy - gAcc * tLand) * 0.28;
          by = Math.max(0.22, 0.22 + bVy * dt2 - 0.5 * gAcc * dt2 * dt2);
          const tSlide = Math.min(dt, tLand + 0.35);
          bx = d.sx + d.vx * tSlide;
          bz = d.sz + d.vz * tSlide;
          rx = d.rx * tLand; ry = d.ry * tLand; rz = d.rz * tLand;
        } else {
          bx = d.sx + d.vx * dt;
          bz = d.sz + d.vz * dt;
          rx = d.rx * dt; ry = d.ry * dt; rz = d.rz * dt;
        }

        if (d.isOrange) {
          const tx = d.dst.x;
          const ty2 = d.dst.y + hopY;
          const tz2 = d.dst.z;
          x = lerp(bx, tx, pMorph);
          y = lerp(by, ty2, pMorph);
          z = lerp(bz, tz2, pMorph);
          rx = lerp(rx, 0, pMorph);
          ry = lerp(ry, 0, pMorph);
          rz = lerp(rz, 0, pMorph);
          const cs = lerp(0.42, S.claudeDef.cell * 0.99, pMorph);
          scX = cs / Math.sqrt(hopSq);
          scY = cs * hopSq;
          scZ = cs / Math.sqrt(hopSq);
          tmpCol.copy(cOrangeHDR);
        } else {
          // 白色残骸留在左方地面，保留一镜到底空间记忆
          x = bx; y = by; z = bz;
          scX = scY = scZ = 0.38;
          tmpCol.copy(cWhiteHDR).lerp(cDebris, cl(dt / 0.7));
        }
      }

      dummy.position.set(x, y, z);
      dummy.rotation.set(rx, ry, rz);
      dummy.scale.set(scX, scY, scZ);
      dummy.updateMatrix();
      S.voxMesh.setMatrixAt(i, dummy.matrix);
      S.voxMesh.setColorAt(i, tmpCol);
    }
    S.voxMesh.instanceMatrix.needsUpdate = true;
    S.voxMesh.instanceColor.needsUpdate = true;

    // Claude 眼睛（聚合超过 82% 后显现并跟随跳跃）
    S.eyeGroup.visible = pMorph > 0.82;
    S.eyeGroup.position.set(0, hopY, 0);
    S.eyeGroup.scale.set(1 / Math.sqrt(hopSq), hopSq, 1 / Math.sqrt(hopSq));

    // 4. 翠绿 Lean 发光盒（2.95s 升起）
    const pLean = eo(cl((lt - 2.95) / 0.5));
    S.leanBox.visible = pLean > 0.01;
    S.leanBox.position.set(0, lerp(-1.5, 1.26, pLean), 0);
    S.leanBox.scale.setScalar(lerp(0.6, 1.0, pLean));

    S.greenRing.material.opacity = pLean * 0.78;
    S.greenRing.scale.setScalar(lerp(0.4, 1.25, pLean));

    // 5. 1600 实例代码平原 + 翠绿扫描光波（3.45s 起铺开，4.05s 起绿波席卷）
    const pCode = eo(cl((lt - 3.4) / 1.05));
    const sweepR = eo(cl((lt - 4.0) / 1.85)) * 55;
    S.codeMesh.visible = pCode > 0.01;
    S.sweepRing.visible = sweepR > 0.8 && sweepR < 53;
    if (S.sweepRing.visible) {
      S.sweepRing.scale.setScalar(sweepR);
      S.sweepRing.material.opacity = cl(1 - sweepR / 55) * 0.92;
    }

    const cGreenCode = new THREE.Color(0.06, 1.55, 0.68);
    if (S.codeMesh.visible) {
      const maxDist = 56 * pCode;
      for (let i = 0; i < S.codeItems.length; i++) {
        const it = S.codeItems[i];
        if (it.dist > maxDist) {
          dummy.scale.set(0, 0, 0);
        } else {
          const appear = eo(cl((maxDist - it.dist) / 4.5));
          const isSwept = it.dist < sweepR;
          dummy.position.set(it.cx, 0.04, it.cz);
          dummy.rotation.set(0, 0, 0);
          dummy.scale.set(it.bw * appear, isSwept ? 1.4 : 1.0, 1);
          S.codeMesh.setColorAt(i, isSwept ? cGreenCode : it.baseCol);
        }
        dummy.updateMatrix();
        S.codeMesh.setMatrixAt(i, dummy.matrix);
      }
      S.codeMesh.instanceMatrix.needsUpdate = true;
      S.codeMesh.instanceColor.needsUpdate = true;
    }

    // 6. 实时动态点光源照亮金属地面网格（克制亮度，保留暖橙/翠绿反光池不过曝）
    S.ptWhite.intensity = lt < tBoom ? 1.5 : Math.max(0, 1.5 * (1 - (lt - tBoom) / 0.6));
    S.ptOrange.intensity = lt > 1.3 ? 2.8 : 0;
    S.ptOrange.position.set(0, 1.8 + hopY, 0.6);
    S.ptGreen.intensity = pLean * 3.0;
    S.ptGreen.position.set(0, 1.4, 0);

    eng.bloomPass.strength = 0.85;
    eng.bloomPass.radius = 0.62;
    eng.bloomPass.threshold = 0.58;
    eng.renderPass.scene = S.scene;
    eng.renderPass.camera = S.camera;
    eng.composer.render();
  }

  // ============================================================================
  // 场景 B（M12）：白色冲击波 → 240 张弯曲 3D 纸页龙卷风 → 摩天叠纸白塔百米拉远 + 塔尖 Claude 小人
  // ============================================================================
  let M12_STATE = null;
  function getM12Scene() {
    if (M12_STATE) return M12_STATE;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x040508);
    scene.fog = new THREE.FogExp2(0x040508, 0.013);

    const camera = new THREE.PerspectiveCamera(48, W / H, 0.1, 260);

    scene.add(new THREE.AmbientLight(0x283244, 0.95));
    const keyLight = new THREE.DirectionalLight(0xffffff, 1.35);
    keyLight.position.set(16, 48, 26);
    scene.add(keyLight);
    const rimLight = new THREE.DirectionalLight(0x7dd3fc, 0.45);
    rimLight.position.set(-20, 20, -16);
    scene.add(rimLight);

    const ptGreen = new THREE.PointLight(0x18f28d, 2.4, 24, 1.5);
    scene.add(ptGreen);
    const ptOrange = new THREE.PointLight(0xff6b2b, 2.2, 22, 1.5);
    scene.add(ptOrange);

    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(260, 260),
      new THREE.MeshStandardMaterial({ map: makeGridTexture(), roughness: 0.68, metalness: 0.18 })
    );
    floor.rotation.x = -Math.PI * 0.5;
    scene.add(floor);

    // 1. 白色高亮冲击波圆环
    const shockRing = new THREE.Mesh(
      new THREE.RingGeometry(0.82, 1.0, 96),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(3.2, 3.2, 3.2), side: THREE.DoubleSide, transparent: true, opacity: 1 })
    );
    shockRing.rotation.x = -Math.PI * 0.5;
    shockRing.position.y = 0.08;
    scene.add(shockRing);

    // 2. 5 座带叠页横纹质感的摩天白纸塔
    const towerTex = makePaperTowerTexture();
    const towerMat = new THREE.MeshStandardMaterial({
      map: towerTex,
      color: 0xf4f7fb,
      emissive: new THREE.Color(0.18, 0.2, 0.24),
      roughness: 0.55,
      metalness: 0.05,
    });
    const towerDefs = [
      { x: 0, z: 0, w: 2.55, maxH: 36.0, delay: 0.0 },
      { x: -13, z: -9, w: 2.1, maxH: 22.0, delay: 0.22 },
      { x: 14, z: -11, w: 2.2, maxH: 25.5, delay: 0.32 },
      { x: -17, z: 8, w: 1.8, maxH: 15.0, delay: 0.4 },
      { x: 16, z: 9, w: 1.9, maxH: 18.0, delay: 0.46 },
    ];
    const towerMeshes = towerDefs.map(d => {
      const m = new THREE.Mesh(new THREE.BoxGeometry(d.w, 1, d.w), towerMat);
      m.position.set(d.x, 0, d.z);
      scene.add(m);
      return m;
    });

    // 3. 塔尖组合：翠绿 Lean 发光盒 + 3D Claude 像素小人
    const tipGroup = new THREE.Group();
    const leanBox = createLeanBoxGroup();
    leanBox.position.y = 1.26;
    tipGroup.add(leanBox);
    const claude = createClaudeMascotGroup(0.95);
    claude.position.y = 2.55;
    tipGroup.add(claude);
    scene.add(tipGroup);

    // 4. 240 张真实弯曲 3D 白纸页涡流（带受光面明暗层次）
    const paperGeo = makeCurvedPaperGeo(1.25, 1.72);
    const paperMat = new THREE.MeshStandardMaterial({
      color: 0xf8fafc,
      emissive: new THREE.Color(0.22, 0.24, 0.28),
      roughness: 0.5,
      side: THREE.DoubleSide,
    });
    const paperCount = 240;
    const paperMesh = new THREE.InstancedMesh(paperGeo, paperMat, paperCount);
    scene.add(paperMesh);

    const paperData = [];
    for (let i = 0; i < paperCount; i++) {
      paperData.push({
        s1: hash32(i * 7 + 1),
        s2: hash32(i * 7 + 2),
        s3: hash32(i * 7 + 3),
        s4: hash32(i * 7 + 4),
      });
    }

    M12_STATE = {
      scene, camera, ptGreen, ptOrange, shockRing,
      towerDefs, towerMeshes, tipGroup,
      paperMesh, paperData, dummy: new THREE.Object3D(),
    };
    return M12_STATE;
  }

  function scenePaperTower3D(t, t0 = 0, o = {}) {
    const lt = Math.max(0, t - t0);
    const eng = attachCanvas(o.z || 4);
    const S = getM12Scene();
    const dummy = S.dummy;

    const pShock = eo(cl(lt / 0.85));
    const pZoomOut = eio(cl((lt - 0.72) / 2.5));
    const pPushTip = eio(cl((lt - 3.55) / 1.0));

    const ex = lerp(lerp(-3.6, -15.0, pZoomOut), -2.4, pPushTip);
    const ey = lerp(lerp(6.8, 27.0, pZoomOut), 40.5, pPushTip);
    const ez = lerp(lerp(12.8, 56.0, pZoomOut), 14.5, pPushTip);
    S.camera.position.set(ex, ey, ez);
    S.camera.lookAt(0, lerp(lerp(2.5, 19.5, pZoomOut), 37.5, pPushTip), 0);

    // 1. 白色冲击波
    S.shockRing.visible = lt < 1.85;
    if (S.shockRing.visible) {
      const r = 1.4 + pShock * 32;
      S.shockRing.scale.setScalar(r);
      S.shockRing.material.opacity = cl(1 - lt / 1.75);
    }

    // 2. 摩天白纸塔拔地而起
    let mainTopY = 0;
    S.towerDefs.forEach((d, idx) => {
      const h = d.maxH * eo(cl((lt - 0.75 - d.delay) / 2.2));
      const mesh = S.towerMeshes[idx];
      if (idx === 0) mainTopY = h;
      mesh.visible = h > 0.1;
      mesh.scale.set(1, Math.max(0.1, h), 1);
      mesh.position.y = h * 0.5;
    });

    // 3. 塔尖上的 Lean 绿盒 + Claude 小人随塔顶升空
    S.tipGroup.position.set(0, mainTopY, 0);
    S.ptGreen.position.set(0, mainTopY + 1.5, 0.5);
    S.ptOrange.position.set(0, mainTopY + 3.6, 0.8);

    // 4. 240 张弯曲 3D 纸页螺旋飞舞上升
    const pSwirl = cl((lt - 0.18) / 0.5);
    S.paperMesh.visible = pSwirl > 0.01;
    if (S.paperMesh.visible) {
      for (let i = 0; i < S.paperData.length; i++) {
        const d = S.paperData[i];
        const rad = 2.4 + d.s1 * 24 * eo(cl(lt / 1.6));
        const ang = d.s2 * Math.PI * 2 + lt * (1.1 + d.s3 * 1.45);
        const py = (d.s4 * 42 + lt * (7.5 + d.s1 * 6.5)) % 46;
        dummy.position.set(Math.cos(ang) * rad, py, Math.sin(ang) * rad);
        dummy.rotation.set(lt * 2.1 + i * 0.7, ang * 1.5, d.s3 * Math.PI);
        const sc = pSwirl * (0.75 + d.s4 * 0.65);
        dummy.scale.setScalar(sc);
        dummy.updateMatrix();
        S.paperMesh.setMatrixAt(i, dummy.matrix);
      }
      S.paperMesh.instanceMatrix.needsUpdate = true;
    }

    eng.bloomPass.strength = 0.78;
    eng.bloomPass.radius = 0.56;
    eng.bloomPass.threshold = 0.62;
    eng.renderPass.scene = S.scene;
    eng.renderPass.camera = S.camera;
    eng.composer.render();
  }

  window.sceneCodeHighway3D = sceneCodeHighway3D;
  window.scenePaperTower3D = scenePaperTower3D;
  window.createClaudeMascotGroup = createClaudeMascotGroup;
})();
