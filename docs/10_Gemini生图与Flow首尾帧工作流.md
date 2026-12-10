# 10 · Gemini 生图 + gflow-cli 首尾帧视频工作流（实验分支 `feat/gemini-flow-style`）

本工作流用于探索 **「Gemini / Nano Banana 锁定视觉锚点生成 9:16 首尾帧 → Google Flow（通过 `gflow-cli` 或网页）生成首尾帧平滑运镜片段 → 管线叠加中文大字 / 数据 / 字幕并做 `-14 LUFS` 混音」** 的短片做法。

---

## 一、核心原则：按题材定画风 + 去「AI 塑料感」三铁律

1. **画风随题材走，不套死固定模版**：根据每期内容决定物理质感（如显微实体微距、磨砂建筑模型、手撕纸艺定格、光学玻璃推演等），严禁用廉价泛光 3D 塑料感。
2. **三道锁死前后一致性**：
   - **① 全局视觉锚点图（`素材/首尾帧/style_anchor.png`）**：先单独生成 1 张锚点图由人拍板材质、色板和打光；后面每一镜生成首/尾帧都必须带着它当参考图；
   - **② 同镜尾帧双参考**：生成 `<id>_end.png` 时，必须同时带 `style_anchor.png` 与本镜 `<id>_start.png`；
   - **③ 跨镜连续接力（`chain_prev_end: true`）**：上一镜的尾帧可直接原地复制为下一镜首帧，天然对齐机位与光线，减少 AI 跳切。
3. **9:16 竖屏零字 + 安全区留白**：
   - 提示词强制禁写一切嵌入式文字、字母、数字、Logo、水印（避免 AI 乱码；文字全由后期 `kit.js` / `scenes.js` 矢量渲染）；
   - 上 `12%`（右上角角标）与下 `22%`（`1560px` 中文字幕带）留白，生成图片后立刻跑 `gen_frames_gemini.py --mode check --safezone` 直观核查。
4. **真实事实红线**：AI 生成片段只负责概念隐喻、微观结构演示或情绪转场；**新闻画面、财报论文数据、官网原件仍必须用 `webhl.py` 原件或 `yt-dlp` 一手真视频**，绝不用 AI 伪造事实截图。

---

## 二、主推执行流：`gflow-cli`（直接使用你的 Google Flow 账号额度）

本管线原生集成了开源 [`ffroliva/gflow-cli`](https://github.com/ffroliva/gflow-cli) 的真实命令约定（生图用 Nano Banana **不扣视频积分**，只有生成视频计入 Flow 积分）：

### 0. 环境准备（仅初次配置一次）
```bash
uv tool install gflow-cli
uv tool run --from gflow-cli playwright install chromium

# 如使用本地代理（必须无密码且 Browser Proxy 与 HTTPS_PROXY 同出口）：
export GFLOW_CLI_BROWSER_PROXY=http://127.0.0.1:7897
export HTTPS_PROXY=http://127.0.0.1:7897

gflow auth login --browser chrome   # 弹出 Chrome 登录你自己有 Flow 权限的 Google 账号
gflow credits user                  # 查询可用积分（不耗积分）
gflow doctor                        # 自检环境（退出码 33 表示有待处理项）
```

> **使用注意事项与成本护栏**：
> - `veo-fast`、`veo-quality`、`omni-flash` 已于 `2026-12-07` 停用，本管线默认视频模型为 **`veo-lite`**（Veo 3.1 Lite，也可选 **`omni-1.2`**）；
> - `gflow-cli` 中**带尾帧 `--end-frame` 的任务在无头模式下会被 Flow 拒绝**，因此工具默认使用 `--browser-visibility headed` 在你的可见 Chrome 中执行；
> - 计费请求**绝不自动重试**；若中断，请先运行 `gflow credits user` 核对额度再用 `--only <id>` 续跑；
> - 如需接 MCP 客户端，可注册零扣费模式 `gflow mcp run --no-spend`。请遵守 Google Labs 与相关订阅条款。

### 1. 初始化并填写首尾帧分镜清单
```bash
python pipeline.py init ep30_demo --style gemini-flow
# 编辑 episodes/ep30_demo/film/flow_manifest.json 填入各镜首尾帧与运镜提示词
```

### 2. 生成首尾帧并过安全区校验（拍板前零积分消耗）
```bash
# 先干跑预览命令清单与引用关系：
python pipeline.py flow ep30_demo frames --mode gflow --dry-run

# 实际调用 gflow 生成 style_anchor + 各镜 _start.png / _end.png，并自动做 9:16 + 安全区检查：
python pipeline.py flow ep30_demo frames --mode gflow --safezone
# 检查 outputs: kf/首尾帧总览_v1.jpg、kf/首尾帧安全区检视.jpg
```

### 3. 生成 Google Flow 首尾帧视频并入库质检
```bash
# 先预演视频生成计划并设单镜积分上限（零扣费检查）：
python pipeline.py flow ep30_demo videos --mode gflow --dry-run --max-credits 30

# 实际驱动 Flow 生成 9:16 首尾帧过渡片段 -> 素材/视频/<id>.mp4，并出 Start/Mid/End 三格抽检图：
python pipeline.py flow ep30_demo videos --mode gflow --max-credits 30 --write-shots-snippet
# 检查 output: kf/flow_clips_check.jpg，直接把打印的 sh(...) 片段粘入 film/shots.js
```

### 4. 进入标准配音与渲染管线（`prep` -> `build` -> `dull_scan`）
- `prep.py` 抽帧时通过 `-an` 自动剥离 AI 视频的原始音频，确保不污染中文配音与 `-14 LUFS` 音轨；
- `film/scenes.js` 通过 `vid()` 调用预抽帧画面并叠加矢量大字、标注、中文字幕；
- 最终运行 `python pipeline.py build ep30_demo --workers 2` 与 `dull_scan.py` 完成成片。

---

## 三、两种备选协作方式

1. **手动网页协作 / 脚本导出模式（`--mode export`，默认不花积分）**：
   - 运行 `python pipeline.py flow ep30_demo frames --mode export` 与 `videos --mode export`；
   - 自动导出两份带提示词块与参考图清单的手册（`资料/首尾帧提示词手册.md`、`资料/Flow首尾帧运镜手册.md`）以及两份可直接运行的脚本（`资料/run_gflow_frames.sh`、`资料/run_gflow_videos.sh`）；
   - 手动从 Flow 网页下载完图片或 MP4 放进 `素材/首尾帧/` 与 `素材/视频/` 后，跑 `--mode check --safezone` 和 `--mode ingest --write-shots-snippet` 即可无缝接入后续合成。
2. **官方 API 全自动模式（`--mode api`）**：
   - 在 `.env` 中填写 `GEMINI_API_KEY=...` 并安装 `pip install google-genai`；
   - 分别运行 `--mode api` 调用 `gemini-2.5-flash-image`（`aspect_ratio="9:16"`）与 `veo-3.1-generate-preview`（`last_frame` 插值），生成后自动触发相同质检。
