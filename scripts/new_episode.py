"""跨平台一键初始化新一期「AI来龙去脉」视频工程（无需 Bash 或 Node.js）：
自动从 templates/episode/ 拷贝全套纯 Python 工具链与浏览器渲染模板，并生成当日 <YYMMDD>文案V1.md。
用法:
  python scripts/new_episode.py ep29_xxx [成片文件名] [--root 仓库根目录] [--account AI来龙去脉]
"""
import argparse
from datetime import datetime
import re
import shutil
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

REPO_ROOT = Path(__file__).resolve().parents[1]
TPL_DIR = REPO_ROOT / "templates" / "episode"
TOOLS_SRC = TPL_DIR / "tools"
FILM_SRC = TPL_DIR / "film"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name", help="单期目录英文代号，如 ep29_deepseek_v5")
    ap.add_argument("outname", nargs="?", default="", help="输出成片文件名（不含 .mp4），默认 <name>_v1")
    ap.add_argument("--root", default=str(REPO_ROOT), help="工作区根目录，默认当前仓库根目录")
    ap.add_argument("--account", default="AI来龙去脉", help="右上角角标名称")
    ap.add_argument(
        "--style",
        choices=["standard", "gemini-flow"],
        default="standard",
        help="模板模式：standard(标准管线) 或 gemini-flow(Gemini生图 + gflow-cli 首尾帧视频)",
    )
    args = ap.parse_args()

    outname = (args.outname or f"{args.name}_v1").removesuffix(".mp4")
    ep_dir = Path(args.root).resolve() / "episodes" / args.name
    if ep_dir.exists():
        raise SystemExit(f"目录已存在：{ep_dir}")

    dirs = ["tools", "film/cuts", "film/img", "film/out", "film/seq", "tts", "kf", "资料", "素材/视频", "素材/空镜", "素材/网页", "素材/海报"]
    if args.style == "gemini-flow":
        dirs.append("素材/首尾帧")
    for sub in dirs:
        (ep_dir / sub).mkdir(parents=True, exist_ok=True)

    for f in TOOLS_SRC.glob("*.py"):
        shutil.copy2(f, ep_dir / "tools" / f.name)
    for f in FILM_SRC.iterdir():
        if f.is_file():
            if f.name == "flow_manifest.example.json" and args.style != "gemini-flow":
                continue
            shutil.copy2(f, ep_dir / "film" / f.name)
    if args.style == "gemini-flow":
        ex_mf = ep_dir / "film" / "flow_manifest.example.json"
        if ex_mf.is_file():
            shutil.copy2(ex_mf, ep_dir / "film" / "flow_manifest.json")

    for tool_name in ("build_v1.py", "patch.py"):
        tp = ep_dir / "tools" / tool_name
        tp.write_text(
            re.sub(r'DEFAULT_OUT = ".*?"', f'DEFAULT_OUT = "{outname}.mp4"', tp.read_text(encoding="utf-8")),
            encoding="utf-8",
        )

    kit_p = ep_dir / "film" / "kit.js"
    kit_p.write_text(
        kit_p.read_text(encoding="utf-8").replace("'AI来龙去脉'", repr(args.account)),
        encoding="utf-8",
    )

    (ep_dir / "film" / "img_manifest.js").write_text("window.IMG_MANIFEST = [];\n", encoding="utf-8")
    (ep_dir / "film" / "seqinfo.js").write_text("const SEQN = {};\nwindow.SEQN = SEQN;\n", encoding="utf-8")
    (ep_dir / "film" / "shots.js").write_text(
        """// 镜头表：sh(id, 起秒, 止秒, { src, ss: 入点秒, m: 'full'|'fill'|'rot'|'blur'|'img', cx: 裁切中心(按1920宽), ch: 裁高比例躲台标 })
const V = '../素材/视频/', B = '../素材/空镜/';
const SH = [];
function sh(id, a, b, o) { SH.push(Object.assign({ id, a, b, rate: 1, m: 'full', cx: 960 }, o)); }
(function () {
  // 示例：sh('open', 0, TOTAL, { m: 'img' });
})();
const SHID = Object.fromEntries(SH.map(s => [s.id, s]));
window.SH = SH; window.SHID = SHID;
""",
        encoding="utf-8",
    )
    (ep_dir / "film" / "kf.js").write_text(
        """// 关键帧：renderKF(n)，6-8 张终稿画质静帧（含纸纹/光影/阴影/字幕/HUD）
const KTOTAL = 85;
function renderKF(n) {
  if (n === 1) {
    paper();
    bigT(1, 0, 56, 360, '关键帧示例', { fs: 110, col: C.ink, st: 0 });
    caption('第一句示例字幕，');
    hud(4.0 / KTOTAL);
  }
}
window.renderKF = renderKF;
""",
        encoding="utf-8",
    )
    scenes_tpl = (
        """// 全片画面纯函数（Gemini + gflow-cli 首尾帧模式：Flow 无声实拍质感视频底图 + kit.js 矢量大字/数据标注 + 字幕）
// 注意：Flow 视频通过 prep.py 预抽帧为 seq/<id>/ 并用 vid() 驱动；真实网页证据仍用 web()/page() 保持真实可核查
const D = {};
// D.s01_hook = t => {
//   vid('s01_hook', t, { z0: 1.0, push: 0.04 });
//   bigT(t, 0.25, 56, 156, '一句核心钩子', { fs: 84, col: '#FFFFFF', st: 12, z: 16 });
// };

function render(t) {
  root.innerHTML = '';
  root.style.background = '#000';
  const s = SH.find(x => t >= x.a && t < x.b) || SH[SH.length - 1];
  if (s && D[s.id]) D[s.id](t);
  caps(t);
  hud(t / TOTAL);
}
window.render = render;
"""
        if args.style == "gemini-flow"
        else """// 全片画面纯函数：render(t) 按成片秒数 t 绘制单帧
const D = {};
// D.open = t => { paper(); ... };

function render(t) {
  root.innerHTML = '';
  root.style.background = '#000';
  const s = SH.find(x => t >= x.a && t < x.b) || SH[SH.length - 1];
  if (s && D[s.id]) D[s.id](t);
  caps(t);
  hud(t / TOTAL);
}
window.render = render;
"""
    )
    (ep_dir / "film" / "scenes.js").write_text(scenes_tpl, encoding="utf-8")

    storyboard_tpl = (
        """# 分镜 v1（实验工作流：Gemini 生图 + gflow-cli 首尾帧视频）

## 〇、本期画风定位与锚点策略
- **画风定位（按题材定制）**：
- **主题取色表（3–4 色锚点，避免色彩漂移）**：
- **视觉锚点图（`素材/首尾帧/style_anchor.png`）设计说明**：
- **AI 镜头 vs 真实一手素材配比**（事实证据、网页高亮、真人物口播仍用真实原件，`flow_manifest.json` 仅负责概念物理演示与转场）：

## 一、首尾帧连续性与运镜表（填入 `film/flow_manifest.json`）
| 镜头 ID | 关联句号 | 目标秒数 | 是否承接上一镜尾帧 (`chain_prev_end`) | 首帧画面 (`_start.png`) | 尾帧画面 (`_end.png`) | Flow 首尾帧过渡动作 (`veo-lite` / `omni-1.2`) | 后期前端叠加 |
|---|---|---|---|---|---|---|---|

## 二、逐句分镜
| # | 时间 | 口播 | 画面来源（Flow 片段 / 网页原件 / 实拍） | 动效/叠层 | 为什么这样配 |
|---|---|---|---|---|---|

## 三、去塑料感 & 9:16 安全区自检清单
- [ ] 所有 Gemini 提示词明确约束「9:16 竖屏、零嵌入文字、无塑料 CGI 质感」；
- [ ] 已保留顶部 `12%` 角标区与底部 `22%` 字幕带干净留白（跑完 `gen_frames_gemini.py --mode check --safezone` 肉眼确认）；
- [ ] 每条镜头生成 `_end.png` 时均附带 `style_anchor.png` + `_start.png` 参考锁定一致；
- [ ] 事实性新闻、财报、论文证据均采用 `webhl.py` 真实网页或一手实拍，不用 AI 生成图替代真实证据。

## 四、待拍板确认项
"""
        if args.style == "gemini-flow"
        else """# 分镜 v1

## 〇、选用风格
- 风格库编号与名称：
- 为什么适合本期题材：
- 与上一期的配色/主线物件区分：

## 一、这期怎么做
- 核心意象：
- 主题取色表（色值 / 代表含义 / 来源）：
- 段落 → 画面语言切换表（相邻两段不重复）：
- 主线推进路径（母版 ≤2–3 次）：

## 二、逐句分镜
| # | 时间 | 口播 | 画面 | 动效/运镜 | 为什么这样配 |
|---|---|---|---|---|---|

## 三、要找的素材（计划，过分镜后再下载）

## 四、待拍板确认项
"""
    )

    today_tag = datetime.now().strftime("%y%m%d")
    docs = {
        f"{today_tag}文案V1.md": f"# {today_tag}文案V1\n\n（正文统一按「YYMMDD文案V<N>.md」命名；当日改稿递增为 V2、V3，跨日重开新日期 V1。一行一短句，空行分段，一段 = 一句配音）\n\n## 口播正文（空行分段，一段 = 一句配音）\n\n",
        "事实核对.md": "# 事实核对\n\n## 结论\n\n## 逐句核对\n| 原稿 | 核对结果与官方出处 | 处理方式 |\n|---|---|---|\n\n## 一句话画面风险提示（不改稿）\n\n## 逻辑体检\n\n## 时长估算\n\n## 来源链接\n",
        "分镜_v1.md": storyboard_tpl,
        "素材清单.md": "# 素材清单\n\n| 文件 | 内容说明 | 用在第几句 | 截取入点与模式 |\n|---|---|---|---|\n",
    }
    for fname, content in docs.items():
        (ep_dir / fname).write_text(content, encoding="utf-8")

    print(f"EPISODE_CREATED {ep_dir}")
    print(f"默认成片输出: {ep_dir / (outname + '.mp4')}")
    if args.style == "gemini-flow":
        print("Gemini + gflow-cli 首尾帧工作流已就绪：")
        print("  1) 编辑 film/flow_manifest.json，先跑 --mode export / --mode gflow --dry-run 核对首尾帧提示词")
        print("  2) 用 `python tools/gen_frames_gemini.py --mode gflow` 生成图片并跑 `--mode check --safezone` 拍板")
        print("  3) 用 `python tools/gen_flow_video.py --mode gflow --dry-run` 看积分计划后再实跑并 `--mode ingest --write-shots-snippet`")


if __name__ == "__main__":
    main()
