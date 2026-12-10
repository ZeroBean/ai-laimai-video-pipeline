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
    ap.add_argument("--style", choices=["standard", "podcast-clip"], default="standard", help="模板风格：standard(标准配音驱动) 或 podcast-clip(⑫ 原声切片轻浮层)")
    args = ap.parse_args()

    outname = (args.outname or f"{args.name}_v1").removesuffix(".mp4")
    ep_dir = Path(args.root).resolve() / "episodes" / args.name
    if ep_dir.exists():
        raise SystemExit(f"目录已存在：{ep_dir}")

    for sub in ("tools", "film/cuts", "film/img", "film/out", "film/seq", "tts", "kf", "资料", "素材/视频", "素材/空镜", "素材/网页", "素材/海报"):
        (ep_dir / sub).mkdir(parents=True, exist_ok=True)

    for f in TOOLS_SRC.glob("*.py"):
        shutil.copy2(f, ep_dir / "tools" / f.name)
    for f in FILM_SRC.iterdir():
        if f.is_file():
            shutil.copy2(f, ep_dir / "film" / f.name)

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
        """// 全片画面纯函数（风格⑫ 原声切片轻浮层：约 80-85% 演播室实拍 + 极简轻浮层 + 仅 2-3 处纯图形独立切出）
// 注意：长镜头用线性倍率 z0: 1.00 + 0.006 * (t - a), push: 0（避免 eo 末尾静止触发闷点）
const D = {};
function slideUp(t, t0, d = 0.28) { return eo(pg(t, t0, d)); }

// 示例实拍镜头：
// D.s1 = t => {
//   vid('s1', t, { z0: 1.00 + 0.007 * t, push: 0 });
//   topShade(380, 0.68);
//   const pSp = slideUp(t, 0.20, 0.30);
//   if (pSp > 0) speakerBadge(lerp(-360, 56, pSp), 1340, '姓名', '身份标签', C.cy);
//   const op = fadeBand(t, 2.40, 5.40);
//   addPillFade(56, 132, '简短凭证/结论标签', C.mint, op, lerp(16, 0, op), { dark: true });
// };

function render(t) {
  root.innerHTML = '';
  root.style.background = '#000';
  const s = SH.find(x => t >= x.a && t < x.b) || SH[SH.length - 1];
  if (s && D[s.id]) D[s.id](t);
  caps(t, { fs: 60 });
  hud(t / TOTAL);
}
window.render = render;
"""
        if args.style == "podcast-clip"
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
        """# 分镜 v1（风格⑫：原声切片轻浮层 · 播客切片模式）

## 〇、选用风格
- 风格库编号与名称：⑫ 原声切片轻浮层（80–85% 实拍切片 + 极简轻浮层 + 仅 2–3 处纯图形独立切出）
- 为什么适合本期题材：以原始访谈/播客原声直出为主体，保留现场情绪与停顿，只在关键原理/阈值/反转节点短暂切出纯图形。
- 配音模式：100% 原视频英文/原声切片（跳过中文 TTS，仅配底层精简中文字幕 `build_clip_timeline.py` + `score.py` -14 LUFS 响度对齐）

## 一、这期怎么做
- 核心结构规划（实拍切片时长占比 ~80–85% + 独立纯图形 ≤2–3 处，每处 ≤10 字主标题）：
- 主题取色表（从人物服装 / 演播室 / 所谈机构取色，2–3 主色）：
- 轻量浮层清单（仅允许 2–8 字胶囊、大数字、双行对比条 `compareBars`、半圆仪表盘 `semiGauge`、倾斜印章，全部避开人脸/发顶与右上角标）：
- 独立纯图形清单（仅 2–3 处，绝不堆长段文字与整页网页密字）：
- **入镜说话人核对清单**：抽帧核查每段切片开场是否先切了听众反打镜头（若是，延迟 `speakerBadge` 入场时间至真实说话人切回镜头）。

## 二、逐句分镜
| # | 时间 | 原声/字幕 | 画面（实拍 cx / 轻浮层 / 独立图卡） | 动效/运镜（长镜头用线性 push:0） | 为什么这样配 |
|---|---|---|---|---|---|

## 三、要找的素材（原视频及对应时间戳）

## 四、待拍板确认项
"""
        if args.style == "podcast-clip"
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
    if args.style == "podcast-clip":
        print("原声切片模式(风格⑫)：请编辑 tools/build_clip_timeline.py 生成 timeline.json / timeline.js（跳过中文 TTS）。")


if __name__ == "__main__":
    main()
