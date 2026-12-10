# 第29期完整范例 · 《奥特曼喊刹车：给 AI 划智力上限》（风格 ⑫ 原声切片轻浮层）

本期采用 **风格 ⑫「原声切片轻浮层」（播客切片模式）**：

- **全长**：`107.39s`（`3222` 帧，`1080×1920 @30fps`）
- **原声实拍占比**：`90.81s`（**`84.6%`**，三人演播室原视频直出 + 极简轻浮层）
- **独立纯图形切出**：仅 **3 处**（`16.58s` / `15.4%`）：裂纹锁弱点图卡、机器时间 vs 人类时间剪刀差曲线、困惑度智力上限刻度尺
- **配音策略**：**100% 原版英文播客原声 + 精简中文字幕**（无中文 TTS、无 BGM、`-14.4 LUFS` 响度标准化）

## 关键帧与成片抽帧预览

- 关键帧总览（方案三·高占比原片切片版）：[`kf/关键帧总览_v4.jpg`](kf/关键帧总览_v4.jpg)
- 成片 24 帧抽帧总览：[`kf/成片v2_抽帧总览.jpg`](kf/成片v2_抽帧总览.jpg)

## 本地复现步骤

在仓库根目录安装依赖并完成 `python smoke_check.py` 后，进入本期范例目录执行：

```bash
cd examples/ep29_altman_cap

# 1. 下载源播客视频（Sam Altman & Ben Horowitz on The a16z Show，≤1080p）
mkdir -p 素材/视频
yt-dlp -f "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080]" \
  --merge-output-format mp4 \
  -o "素材/视频/a16z_altman.mp4" \
  "https://www.youtube.com/watch?v=oXqDllZfe5g"

# 2. 按原声 Whisper 时间戳生成 timeline.json 与 film/timeline.js（跳过 TTS）
python tools/build_clip_timeline.py

# 3. 预抽 30fps 实拍视频序列（film/seq/ 与 film/seqinfo.js）
python tools/prep.py

# 4. 渲染全片 + 响度标准化合成
python tools/build_v1.py 奥特曼喊刹车_AI智力设限_v2.mp4 --workers 3

# 5. 质检：闷点扫描（期望 DULL_SEGS 0）与 24 帧抽帧总览
python tools/dull_scan.py 奥特曼喊刹车_AI智力设限_v2.mp4 3.0
python tools/fsheet.py 奥特曼喊刹车_AI智力设限_v2.mp4 24 kf/成片v2_抽帧总览.jpg
```

> 若调整某几秒轻浮层位置或动画节奏，改完 [`film/scenes.js`](film/scenes.js) 后无需全片重渲，直接用局部热补丁重渲对应秒数即可：`python tools/patch.py 23.0 30.0 --out 奥特曼喊刹车_AI智力设限_v2.mp4`。
