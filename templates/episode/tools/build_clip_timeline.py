"""为「原声切片轻浮层」模式生成精确对时时间轴 tts/timeline.json 与 film/timeline.js。
保留原视频原声与原画面为主景（不走中文 TTS），仅按 Whisper 词级时间戳排布中文字幕屏与音轨剪辑点，
供 score.py（-14 LUFS 响度对齐）与 render.py 直接消费。

用法:
  1. 修改 CUTS 中的原片文件名 SRC_VIDEO 与各段原声起止秒、逐屏中文字幕（每屏 <= 14 字）
  2. 运行: python tools/build_clip_timeline.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_VIDEO = "素材/视频/source.mp4"


def parts(s: str):
    """把含 {o|词} / {g|词} / {y|词} 高亮标记的字幕切分为 [[文本, 色号], ...]。"""
    out = []
    pos = 0
    for m in re.finditer(r"\{([ogy])\|([^}]+)\}", s):
        if m.start() > pos:
            out.append([s[pos:m.start()], ""])
        out.append([m.group(2), m.group(1)])
        pos = m.end()
    if pos < len(s):
        out.append([s[pos:], ""])
    return out


def plain_len(s: str) -> int:
    t = re.sub(r"\{[ogy]\|([^}]+)\}", r"\1", s)
    return len(re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", t))


# 格式: (cut_id, src_start_s, src_end_s, [(rel_start_s, "字幕正文含{o|高亮}"), ...])
# 示例（制作新一期原声切片时替换为实际 Whisper 对齐时间点）:
# CUTS = [
#     (
#         "c1",
#         78.36,
#         86.10,
#         [
#             (0.00, "这里放第一屏字幕，"),
#             (2.24, "紧贴原声{o|核心关键词}。"),
#         ],
#     ),
# ]
CUTS: list[tuple[str, float, float, list[tuple[float, str]]]] = []


def main():
    if not CUTS:
        raise SystemExit(
            "请在 tools/build_clip_timeline.py 中填写原声 CUTS（片源区间与 Whisper 词级字幕时间点）后再运行。"
        )

    out = []
    t = 0.20  # 片头 0.20s 呼吸留白
    max_len = 0
    total_screens = 0
    for idx, (cid, a, b, caps) in enumerate(CUTS):
        if idx > 0:
            t += 0.25  # 切片之间留 0.25s 换气间隙
        d = round(b - a, 2)
        scr = []
        for i, (r_start, txt) in enumerate(caps):
            ln = plain_len(txt)
            max_len = max(max_len, ln)
            assert ln <= 14, f"{cid} 第 {i} 屏超过 14 字 ({ln}): {txt}"
            r_end = caps[i + 1][0] if i + 1 < len(caps) else d
            assert r_end > r_start, f"{cid} 第 {i} 屏时间非递增: {r_start} >= {r_end}"
            scr.append({"t": round(t + r_start, 2), "e": round(t + r_end, 2), "p": parts(txt)})
            total_screens += 1
        out.append(
            {
                "n": cid,
                "s": round(t, 2),
                "e": round(t + d, 2),
                "scr": scr,
                "ref": "",
                "raw": "",
                "ct": [],
                "base": round(t, 3),
                "clip": [a, b],
                "src": SRC_VIDEO,
            }
        )
        t += d

    TOTAL = round(out[-1]["e"] + 1.4, 2)
    (ROOT / "tts").mkdir(exist_ok=True)
    (ROOT / "film").mkdir(exist_ok=True)
    (ROOT / "tts" / "timeline.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    js = (
        "// 由 tools/build_clip_timeline.py 自动生成，请勿手改\n"
        f"const TL = {json.dumps(out, ensure_ascii=False)};\n"
        f"const TOTAL = {TOTAL};\n"
        "const SN=n=>TL.find(L=>L.n===n),S=n=>SN(n).s,E=n=>SN(n).e,T0=(n,k=0)=>SN(n).scr[k].t,CE=(n,k=0)=>SN(n).scr[k].e;\n"
        "function AT(n,w){const L=SN(n),q=String(w).replace(/[^\\u4e00-\\u9fffA-Za-z0-9]/g,'');let i=L.ref.indexOf(q);"
        "if(i<0&&L.raw){const j=L.raw.indexOf(q);if(j>=0)i=Math.min(L.ct.length-1,Math.round(j*L.ref.length/Math.max(1,L.raw.length)));}"
        "if(i<0)throw new Error('AT 未找到词: '+n+' '+w);return L.base+L.ct[i];}\n"
        "window.TL=TL;window.TOTAL=TOTAL;window.SN=SN;window.S=S;window.E=E;window.T0=T0;window.CE=CE;window.AT=AT;\n"
    )
    (ROOT / "film" / "timeline.js").write_text(js, encoding="utf-8")
    print(f"TIMELINE_OK TOTAL={TOTAL}s ({round(TOTAL * 30)} frames) | clips={len(out)} | screens={total_screens} | max_len={max_len}")
    print(" ".join(f"{L['n']}=[{L['s']},{L['e']}]" for L in out))


if __name__ == "__main__":
    main()
