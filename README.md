<div align="center">

# AI来龙去脉 · 竖屏 AI 科普视频制作流程

**一篇口播稿（或一个主题）→ 一条 60–100 秒的竖屏成片**

不露脸 · 只有配音 · 真实素材 + 信息图 · 不用 AI 生成图 · 任意 AI Agent 可跑

[快速开始](#快速开始) · [风格库](docs/07_风格库.md) · [动效样例库（在线预览）](https://zerobean.github.io/ai-laimai-video-pipeline/showcase/) · [案例成片](../../releases/tag/cases-v1) · [完整范例](examples/ep28_distill_shicong/)

![风格总览](docs/styles/风格总览.jpg)

</div>

## 目录

- [项目介绍](#项目介绍)
- [快速开始](#快速开始)
- [两种开始方式](#两种开始方式)
- [配置说明](#配置说明)
- [核心流程](#核心流程)
- [风格与样例](#风格与样例)
- [动效样例库（在线预览）](#动效样例库在线预览)
- [用不同的 AI Agent](#用不同的-ai-agent)
- [文档索引](#文档索引)
- [版权](#版权)

## 项目介绍

抖音账号「AI来龙去脉」的视频制作流程，已经做了 28 期。

- **人只拍板，Agent 干活**：写稿/核稿、配音、分镜、找素材、关键帧、渲染、质检都由 Agent 按 [`AGENTS.md`](AGENTS.md) 执行，人在 4 个节点拍板；相邻拍板点之间由 `pipeline.py` 单命令串联跑完。
- **跨平台纯 Python 工具链**：HTML/CSS/SVG 写画面，Playwright 无头浏览器 + FFmpeg `image2pipe` 流式渲染，Linux / macOS / Windows 通用（无需 Bash 或 Node.js）；改一处只用热补丁补渲那几秒。
- **高清编码 + 严格质检**：默认 `H.264 High@4.2 · CRF 15 · maxrate 18M` 平衡高清输出；配音逐字识别对齐字幕，成片二次 ASR 复核 + 双层闷点扫描（自动报出最低运动量 Top 3 复核）+ `≤ 2.95 MB` 高清总览图。
- **可视化风格库 & 动效样例库**：12 种实发成片风格 + [在线 9:16 动效样例库](https://zerobean.github.io/ai-laimai-video-pipeline/showcase/)（`M01`–`M10` 实时直跑 `kit.js`，一键复制分镜暗号）。
- **可复刻**：附第 28 期（标准配音驱动）与第 29 期（⑫ 原声切片轻浮层）完整范例，脚本、分镜、时间轴全在，照着跑出同一条片子。

## 快速开始

```bash
git clone https://github.com/ZeroBean/ai-laimai-video-pipeline.git && cd ai-laimai-video-pipeline
pip install -r requirements.txt
cp .env.example .env                             # 按需填写密钥，不填也能自动降级跑通

# 1. 5 秒跨平台环境自检（依赖 / FFmpeg / 无头浏览器 1080×1920 渲染）
python smoke_check.py

# 2. 新建一期并按阶段推进（两拍板点之间一键串联）
python pipeline.py init  ep29_xxx [成片名]       # 初始化目录与当日 <YYMMDD>文案V1.md
python pipeline.py tts   ep29_xxx                # 整句配音（豆包 2.0 / Edge-TTS / 本地降级）
python pipeline.py fetch ep29_xxx                # 按清单批量下素材、网页就地汉化、出缩略图
python pipeline.py kf    ep29_xxx                # 渲关键帧并拼高清总览（720×1280，≤2.95MB）
python pipeline.py prep  ep29_xxx --stills 1.2 8 # 逐字对时 + 时间轴 + 预抽帧 + 预检网格
python pipeline.py build ep29_xxx --workers 2    # 多进程高清渲染 + 闷点扫描 + 二次 ASR + 24帧总览
python pipeline.py patch ep29_xxx 12.4 16.2      # 有问题只补渲那几秒，自动校验帧数一帧不差
python pipeline.py check ep29_xxx                # 检查单期文件与成片状态
```

<details>
<summary><b>复刻第 28 期完整范例（Linux / macOS 原生 Shell + Node 工具链）</b></summary>

```bash
cd examples/ep28_distill_shicong
bash tools/fetch_assets.sh                         # 下素材、截网页、抽帧（约 10 分钟）
bash tools/build_v1.sh                             # 渲染全片 + 配音（3 核约 17 分钟）
python tools/dull_scan.py 国产AI师从美国_v1.mp4      # 闷点检查，期望 DULL_SEGS 0
python tools/final_qc.py  国产AI师从美国_v1.mp4      # 字幕逐屏对时
```

> 范例已附配音和字幕时间轴，不填任何密钥也能跑通。改了画面只补渲那几秒：`bash tools/patch.sh 43.9 48.1`

</details>

## 两种开始方式

```bash
# 方式 1：跨平台纯 Python 单入口（推荐，Linux / macOS / Windows 通用）
python pipeline.py init ep29_xxx [成片名]      # 自动生成当日 <YYMMDD>文案V1.md

# 方式 2：Linux / macOS 原生 Shell + Node 工具链
bash scripts/new_episode.sh ep29_xxx
```

| | 你给什么 | Agent 先做什么 |
|---|---|---|
| **A. 上传口播稿** | 写好的稿子 | 原样存入当日 `<YYMMDD>文案V1.md`、**默认不改稿**，逐句核对事实后交结论给你 |
| **B. 给一个主题** | 一句话主题 / 新闻链接 | 调研 → 选结构（新闻型 / 解释型 / 方法型 / 核查型）→ 写 `<YYMMDD>文案V1.md`（3 个标题 + `## 口播正文` + 逻辑体检）→ 等你改稿 |

正文统一按 `<YYMMDD>文案V<N>.md` 命名（当日修订递增 `V2`/`V3`，跨日重开新日期 `V1`），`tts.py` 与 `pipeline.py` 自动识别最新版并提取 `## 口播正文`（向下兼容旧期 `文案_定稿.md`）。开场话术和写稿规矩见 [docs/08_文案写作.md](docs/08_文案写作.md)。

## 配置说明

**依赖**：Linux / macOS / Windows · Google Chrome（或 Edge / Chromium）· Python 3.9+ · ffmpeg · yt-dlp · faster-whisper · Playwright · edge-tts · 中文字体（Noto Sans CJK / PingFang / 微软雅黑；纯 Python 管线无需 Node.js）

<details>
<summary><b>环境变量（.env）</b></summary>

| 变量 | 说明 |
|---|---|
| `DOUBAO_SPEECH_KEY` | 豆包语音合成 2.0 的 Key，不配时自动降级 `Edge-TTS`（Windows 离线可继续回退 `OneCore`） |
| `TTS_ENGINE` / `TTS_MODE` / `DOUBAO_SPEAKER` / `DOUBAO_RATE` / `DOUBAO_CONTEXT` | 指定配音引擎（`auto\|doubao\|edge\|onecore`）、合成模式（默认 `whole` 整篇连贯，可选 `segment`）、音色（默认 `zh_male_liufei_uranus_bigtts`）、语速（默认 `12`）与豆包 2.0 语气指令 |
| `ARK_API_KEY` | 火山方舟 Key，用真模型实测回答时才需要 |
| `FFMPEG` `FFPROBE` `CHROME` `YTDLP` `PYTHON` | 外部程序路径，不填时 `cfg.py` 会按平台自动探测 |
| `WHISPER_MODEL` | faster-whisper 模型名或本地目录，默认 `small`（离线无缓存自动回退 Edge 词边界/标点权重） |
| `YT_COOKIES` | YouTube 拦机器人时用（只导出 youtube/google 域） |

</details>

<details>
<summary><b>账号统一样式与画质编码标准</b></summary>

- **成片规格**：1080×1920 · 30fps CFR · 只有中文字幕（一屏 ≤14 字，按逗号切）· 无配乐无音效 · 右上角角标 + 底部进度条 · 音轨 48kHz AAC 192k / `-14 LUFS`
- **高清编码**：`H.264 High@4.2 · preset medium · CRF 15 · maxrate 18M · bufsize 36M`（保留 B 帧清晰度），流式管道 JPEG `q=97`，实拍预抽帧 `-q:v 2`
- **总览图标准**：`grid.py` 关键帧总览单格 `720×1280`（>8 张用 `540×960`）、`fsheet.py` 抽帧总览单格 `480px Lanczos`，均渐进式自适应压控在 **`≤ 2.95 MB`**

</details>

## 核心流程

```mermaid
%%{init: {"themeVariables": {"fontSize": "22px"}, "flowchart": {"nodeSpacing": 30, "rankSpacing": 34, "padding": 18, "wrappingWidth": 640}}}%%
flowchart TD
  A(["📝 &nbsp;输入：口播稿 &nbsp;或&nbsp; 一个主题"]):::io
  A --> B["<b>⓪ 写稿</b>（只给主题时）&nbsp; 调研 → 选结构 → 3 个标题 + 文案"]
  B --> C["<b>① 核稿</b> &nbsp; 逐句查事实 → 事实核对.md"]
  A -. 上传了口播稿 .-> C
  C --> P1(["👤 &nbsp;你拍板：改不改稿"]):::gate
  P1 --> D["<b>② 配音</b> &nbsp; 整句合成，读音表定型号和数字 → tts/"]
  D --> E["<b>③ 分镜</b> &nbsp; 先从风格库选风格，再逐句写画面 → 分镜_v1.md"]
  E --> P2(["👤 &nbsp;你拍板：画风和主线"]):::gate
  P2 --> F["<b>④ 找素材</b> &nbsp; 视频 · 网页原件 · 官方发布页 · 空镜"]
  F --> G["<b>⑤ 关键帧</b> &nbsp; 6–8 张终稿画质，挑不同段落"]
  G --> P3(["👤 &nbsp;你拍板：画面质量"]):::gate
  P3 --> H["<b>⑥ 全片</b> &nbsp; 逐字对时 → 字幕时间轴 → 逐帧渲染 → 合成配音"]
  H --> I["<b>⑦ 质检</b> &nbsp; 闷点 · 字幕对时 · 帧数 · 抽帧总览"]
  I -- 有问题：只补渲那几秒 --> H
  I --> P4(["👤 &nbsp;你拍板：看片 + 耳听"]):::gate
  P4 --> J(["🎬 &nbsp;成片 + 封面 + 发布文案"]):::io

  classDef default fill:#F4F5F7,stroke:#9AA0A8,stroke-width:1.5px,color:#1C1F24;
  classDef io fill:#1C1F24,stroke:#1C1F24,color:#FFFFFF;
  classDef gate fill:#FCE7DE,stroke:#D97757,stroke-width:2px,color:#7A3418;
```

<details>
<summary><b>每一步做什么、产出什么</b></summary>

| 步 | 做什么 | 产出 |
|---|---|---|
| ⓪ 写稿 | 只给主题时：调研、选结构、写 3 个标题 + 口播正文（日期+版本号命名） | `<YYMMDD>文案V1.md` |
| ① 核稿 | 逐句查事实；上传的稿默认不改，只提大的逻辑谬误和明确事实错误 | `事实核对.md` |
| ② 配音 | 自动读最新 `<YYMMDD>文案V<N>.md` 整句合成（豆包 2.0 / Edge-TTS / 本地降级） | `tts/` |
| ③ 分镜 | 先从风格库选风格 + 挑动效样例编号（`M01`–`M10`），定配色和主线，逐句写画面 | `分镜_v1.md` |
| ④ 素材 | 一手相关视频绝对优先，其次网页原件就地汉化（自动展开折叠）、官方发布页、Mixkit 空镜；遵守校徽与 Cloudflare 合规边界 | `素材清单.md` |
| ⑤ 关键帧 | 6–8 张终稿画质，挑不同段落；`grid.py` 出高清总览（`720×1280`，`≤2.95MB`） | `kf/` |
| ⑥ 全片 | 逐字对时 → 字幕时间轴 → `-q:v 2` 预抽帧 → `CRF 15` 平衡高清流式渲染 → `-14 LUFS` 混音 | 成片 mp4 |
| ⑦ 质检 | 双层闷点复核（`DULL_SEGS 0` + 最低运动量 Top 3 抽查）、成片二次 ASR 对时、帧数核对、`480px` 高清抽帧总览；有问题仅热补丁补渲那几秒 | 质检日志 |

</details>

## 风格与样例

做过的各期归纳成 **12 种风格**。分镜时先从风格库选一种（或两种组合）；都不合适才提新风格，做成后补进库。**点动图或片名即可播放原片**（每种风格的要素、适合题材、踩过的坑 → [docs/07_风格库.md](docs/07_风格库.md)）。

<table>
<tr>
<td align="center" valign="top" width="33%"><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep23_tiktok_rabbit_hole.mp4"><img src="docs/styles/gif/01.gif" width="200" alt="① 新闻快剪"></a><br><b>① 新闻快剪</b><br><sub>适合：突发新闻、人物事件</sub><br><sub><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep23_tiktok_rabbit_hole.mp4">▶ 第23期 短视频算法翻车</a><br><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep24_huang_comeback.mp4">▶ 第24期 大反转！老黄要杀回来了</a></sub></td>
<td align="center" valign="top" width="33%"><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep27_prompt_outdated.mp4"><img src="docs/styles/gif/02.gif" width="200" alt="② 大字压实拍"></a><br><b>② 大字压实拍</b><br><sub>适合：访谈、演讲里的观点</sub><br><sub><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep27_prompt_outdated.mp4">▶ 第27期 你教AI那一套，其实已经过时了</a></sub></td>
<td align="center" valign="top" width="33%"><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep28_distill_shicong.mp4"><img src="docs/styles/gif/03.gif" width="200" alt="③ 原件 + 时间轴"></a><br><b>③ 原件 + 时间轴</b><br><sub>适合：一连串政策/事件、多家对比</sub><br><sub><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep28_distill_shicong.mp4">▶ 第28期 国产AI，师从美国？</a></sub></td>
</tr>
<tr>
<td align="center" valign="top" width="33%"><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep25_deepseek_shilian.mp4"><img src="docs/styles/gif/04.gif" width="200" alt="④ 手机里发生"></a><br><b>④ 手机里发生</b><br><sub>适合：App 限额、弹窗、AI 操作手机</sub><br><sub><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep25_deepseek_shilian.mp4">▶ 第25期 DeepSeek一限额，我失恋了</a><br><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep15_apple_ai_cn.mp4">▶ 第15期 苹果用户苦等2年的AI到底有什么用</a><br><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep14_ai_waimai.mp4">▶ 第14期 让AI点个外卖为啥这么难</a></sub></td>
<td align="center" valign="top" width="33%"><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep26_deepseek_free_end.mp4"><img src="docs/styles/gif/05.gif" width="200" alt="⑤ 深色状态色"></a><br><b>⑤ 深色状态色</b><br><sub>适合：价格、额度、收费的账</sub><br><sub><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep26_deepseek_free_end.mp4">▶ 第26期 DeepSeek限额，免费AI到头了</a><br><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep12_ai_free.mp4">▶ 第12期 AI这么贵，为什么我们用起来却免费</a></sub></td>
<td align="center" valign="top" width="33%"><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep11_anthropic_s1.mp4"><img src="docs/styles/gif/06.gif" width="200" alt="⑥ 纸面桌面"></a><br><b>⑥ 纸面桌面</b><br><sub>适合：主角是一份文件（招股书、财报）</sub><br><sub><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep11_anthropic_s1.mp4">▶ 第11期 AI造富有多快：五年七个百亿富豪</a></sub></td>
</tr>
<tr>
<td align="center" valign="top" width="33%"><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep18_ai_talent.mp4"><img src="docs/styles/gif/07.gif" width="200" alt="⑦ 双色报纸"></a><br><b>⑦ 双色报纸</b><br><sub>适合：国别对比、报告比例</sub><br><sub><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep18_ai_talent.mp4">▶ 第18期 顶尖AI人才居然被中国人包圆了</a></sub></td>
<td align="center" valign="top" width="33%"><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep19_free_opensource.mp4"><img src="docs/styles/gif/08.gif" width="200" alt="⑧ 涂黑账单"></a><br><b>⑧ 涂黑账单</b><br><sub>适合：算账、揭成本</sub><br><sub><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep19_free_opensource.mp4">▶ 第19期 免费开源才是最狠的生意</a></sub></td>
<td align="center" valign="top" width="33%"><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep13_huawei_ascend.mp4"><img src="docs/styles/gif/09.gif" width="200" alt="⑨ 暗金总图"></a><br><b>⑨ 暗金总图</b><br><sub>适合：产业链、结构全景</sub><br><sub><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep13_huawei_ascend.mp4">▶ 第13期 华为AI芯片凭什么撑起半边天</a></sub></td>
</tr>
<tr>
<td align="center" valign="top" width="33%"><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep16_korea_qwen.mp4"><img src="docs/styles/gif/10.gif" width="200" alt="⑩ 蓝图纸"></a><br><b>⑩ 蓝图纸</b><br><sub>适合：模型族谱、技术谱系</sub><br><sub><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep16_korea_qwen.mp4">▶ 第16期 韩国AI的半壁江山用的是中国模型</a></sub></td>
<td align="center" valign="top" width="33%"><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep17_ai_yueliaoyueben.mp4"><img src="docs/styles/gif/11.gif" width="200" alt="⑪ 场景接力"></a><br><b>⑪ 场景接力</b><br><sub>适合：过程类、变化类（可组合）</sub><br><sub><a href="https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep17_ai_yueliaoyueben.mp4">▶ 第17期 AI越聊越笨，真不是你的错觉</a></sub></td>
<td align="center" valign="top" width="33%"><a href="examples/ep29_altman_cap/"><img src="docs/styles/gif/12.gif" width="200" alt="⑫ 原声切片轻浮层"></a><br><b>⑫ 原声切片轻浮层</b><br><sub>适合：播客/访谈原声切片、轻量注解</sub><br><sub><a href="examples/ep29_altman_cap/">📁 第29期 奥特曼喊刹车：给 AI 划智力上限（范例工程）</a></sub></td>
</tr>
</table>

<details>
<summary><b>全部 23 期原片 · 风格对应表</b></summary>

| 期 | 标题 | 风格 | 时长 | 原片 |
|---|---|---|---|---|
| 第2期 | ChatGPT是怎么来的 | 早期 | 231s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep02_chatgpt.mp4) |
| 第2期（短版） | ChatGPT的核心原理（短版） | 早期 | 100s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep02_short.mp4) |
| 第3期 | 特斯拉Roadster倒挂翻身原理 | 早期（汽车题材试验） | 92s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep03_roadster.mp4) |
| 第4期 | DeepSeek淘汰线 | 已停用·意象比喻（对战 HUD） | 70s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep04_deepseek.mp4) |
| 第5期 | DeepSeek只用3%的脑子 | 已停用·像素/AI 生成图 | 70s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep05_moe.mp4) |
| 第7期 | DeepSeek公开自家印钞机 | 已停用·意象比喻（小票机） | 59s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep07_deepseek_open.mp4) |
| 第9期 | 蔚来融资十余年不如DeepSeek一轮 | 已停用·意象比喻（资金柱） | 78s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep09_deepseek_funding.mp4) |
| 第10期 | AI竞争只剩中美，欧洲日本去哪了 | 已停用·意象比喻（牌桌） | 93s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep10_eu_japan.mp4) |
| 第11期 | AI造富有多快：五年七个百亿富豪 | ⑥ 纸面桌面 | 69s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep11_anthropic_s1.mp4) |
| 第12期 | AI这么贵，为什么我们用起来却免费 | ⑤ 深色状态色 | 68s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep12_ai_free.mp4) |
| 第13期 | 华为AI芯片凭什么撑起半边天 | ⑨ 暗金总图 | 94s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep13_huawei_ascend.mp4) |
| 第14期 | 让AI点个外卖为啥这么难 | ④ 手机里发生 | 91s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep14_ai_waimai.mp4) |
| 第15期 | 苹果用户苦等2年的AI到底有什么用 | ④ 手机里发生 | 73s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep15_apple_ai_cn.mp4) |
| 第16期 | 韩国AI的半壁江山用的是中国模型 | ⑩ 蓝图纸 | 79s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep16_korea_qwen.mp4) |
| 第17期 | AI越聊越笨，真不是你的错觉 | ⑪ 场景接力 | 91s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep17_ai_yueliaoyueben.mp4) |
| 第18期 | 顶尖AI人才居然被中国人包圆了 | ⑦ 双色报纸 | 103s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep18_ai_talent.mp4) |
| 第19期 | 免费开源才是最狠的生意 | ⑧ 涂黑账单 | 92s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep19_free_opensource.mp4) |
| 第23期 | 短视频算法翻车 | ① 新闻快剪 | 71s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep23_tiktok_rabbit_hole.mp4) |
| 第24期 | 大反转！老黄要杀回来了 | ① 新闻快剪 | 86s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep24_huang_comeback.mp4) |
| 第25期 | DeepSeek一限额，我失恋了 | ④ 手机里发生 | 79s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep25_deepseek_shilian.mp4) |
| 第26期 | DeepSeek限额，免费AI到头了 | ⑤ 深色状态色 | 86s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep26_deepseek_free_end.mp4) |
| 第27期 | 你教AI那一套，其实已经过时了 | ② 大字压实拍 | 88s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep27_prompt_outdated.mp4) |
| 第28期 | 国产AI，师从美国？ | ③ 原件+时间轴 | 95s | [▶ 播放 / 下载](https://github.com/ZeroBean/ai-laimai-video-pipeline/releases/download/cases-v1/ep28_distill_shicong.mp4) |

> 第 20–22 期涉及个人隐私，未公开。完整清单见 [`cases.tsv`](cases.tsv)，打包下载见 [Releases · cases-v1](../../releases/tag/cases-v1)。

</details>

**完整范例**：[`examples/ep28_distill_shicong/`](examples/ep28_distill_shicong/)（风格 ③ · 配音驱动） · [`examples/ep29_altman_cap/`](examples/ep29_altman_cap/)（风格 ⑫ · 原声切片轻浮层）

## 动效样例库（在线预览）

> 🎬 **直接打开在线画廊**：**[https://zerobean.github.io/ai-laimai-video-pipeline/showcase/](https://zerobean.github.io/ai-laimai-video-pipeline/showcase/)**（或本地浏览器双击 [`showcase/index.html`](showcase/index.html)）

画廊直接运行模板里真实的 [`templates/episode/film/kit.js`](templates/episode/film/kit.js)（预览与成片渲染共用一份代码），支持**悬停实时播放、点击放大拖动时间轴、按场景筛选，以及一键复制分镜暗号与调用代码**。

| 编号 | 动效名称 | 核心组件 | 最适合的场景 |
|---|---|---|---|
| `M01` | 3D 玻璃层光束穿透 | `glassStack3D` | 跨学科融合、模型蒸馏、产业链穿透 |
| `M02` | 桌台证据叠落 | `evidenceDrop` | 多篇报道/论文/公告连环甩证据 |
| `M03` | 公式 3D 逐级校验阶梯 | `stepVerify` | 推理链、机器验证、报错与修正闭环（无小人） |
| `M04` | 极简图标算术等式 | `iconEquation` | 2–3 秒辟谣反差、商业拆账 |
| `M05` | 背景低透明巨字强调 | `bgWord + bigT` | 单字/双字重音转折（如“所有”“免费”） |
| `M06` | 原件荧光笔扫过 + 红框标注 | `marker + boxT + tagT` | 真网页/财报核心原句锁定 |
| `M07` | 动态滚数 + 倾斜印章定调 | `num + stampT` | 震撼数字冲顶 + 盖章定性 |
| `M08` | 暗底临界线连续推演 | `darkStage + svgRoot` | 曲线/阈值/指数滚数（专治无 BGM 闷点） |
| `M09` | 双色时间轴 + 斜纹空白段 | `paper + timeline` | 多家发布先后对比 + “至今还在等”空白期 |
| `M10` | 双主角拍立得协作时间轴 | `polaroidPair` | 人类专家 × AI / 双主体分工与耗时交代 |

## 用不同的 AI Agent

规矩只写在 [`AGENTS.md`](AGENTS.md) 一份，`bash scripts/sync_rules.sh` 生成各家的规矩文件：

| Agent | 读取的规矩文件 | 启动 |
|---|---|---|
| Claude Code | `CLAUDE.md` | `claude` |
| OpenAI Codex CLI | `AGENTS.md` | `codex` |
| Gemini CLI | `GEMINI.md` | `gemini` |
| Cursor | `.cursor/rules/ai-laimai.mdc` | Agent 模式 |
| Aider / 其他 | `AGENTS.md` | `aider --read AGENTS.md` / 开场让它先读 |

Agent 至少要能执行命令、读写文件；不能联网或不能看图也能跑，缺什么由人补。详见 [docs/09_其他Agent使用.md](docs/09_其他Agent使用.md)。

## 文档索引

| 文档 | 内容 |
|---|---|
| [01 流程SOP](docs/01_流程SOP.md) | 每一步的输入、输出、4 个拍板点、`pipeline.py` 单入口编排 |
| [02 内容与文案规矩](docs/02_内容与文案规矩.md) | 选题、口吻、高密度科普三招、尊重原稿、逻辑体检 |
| [03 画面规矩](docs/03_画面规矩.md) | 一手视频优先、校徽/Cloudflare 红线、原理双色语义动效、高清编码标准 |
| [04 工具说明](docs/04_工具说明.md) | 跨平台 Python 工具链、`pipeline.py`、`kit.js` 组件与旧版脚本说明 |
| [05 质检](docs/05_质检.md) | 双层闷点复核、字幕对时、帧数核对、`480px` 高清抽帧总览 |
| [06 踩坑记录](docs/06_踩坑记录.md) | 下载、网页防遮挡/自动展开、合规边界、编码踩坑 |
| [07 风格库](docs/07_风格库.md) | 12 种风格 + 代表视频 + `M01`–`M10` 动效组件速查 |
| [08 文案写作](docs/08_文案写作.md) | 上传稿 / 给主题自动写稿与 `<YYMMDD>文案V<N>.md` 命名规范 |
| [09 其他 Agent](docs/09_其他Agent使用.md) | Codex、Gemini、Cursor 等的用法与开场话术 |

<details>
<summary><b>仓库目录结构</b></summary>

```text
ai-laimai-video-pipeline/
├── AGENTS.md                 # 所有 AI Agent 规矩源头（CLAUDE/GEMINI/Cursor 由 sync_rules.sh 同步）
├── pipeline.py               # 跨平台单入口阶段编排器（init/tts/fetch/kf/prep/build/patch/check）
├── smoke_check.py            # 5 秒跨平台依赖与 1080×1920 无头渲染冒烟自检
├── showcase/                 # 交互式动效样例库（M01–M10 实时直跑 kit.js，支持 GitHub Pages）
├── templates/episode/        # 新期纯 Python + Playwright 模板（含 kit.js 与全套 tools/*.py）
├── scripts/                  # new_episode.py / new_episode.sh / sync_rules.sh
├── docs/                     # SOP、文案/画面/质检规矩、风格库与踩坑记录
└── examples/ep28_distill_shicong/  # 第 28 期完整可复刻范例
```

</details>

## 版权

代码以 [MIT](LICENSE) 开源。案例成片、文案、分镜版权归「AI来龙去脉」，仅供学习交流。成片中的新闻画面、宣传片、网页截图等第三方内容版权归原权利人（来源见各期 `素材清单.md`）；仓库不附带素材，如有异议请提 Issue。
