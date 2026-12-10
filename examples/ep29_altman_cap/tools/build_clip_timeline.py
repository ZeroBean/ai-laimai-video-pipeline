"""为纯原声切片模式生成精确逐字同步时间轴 tts/timeline.json 与 film/timeline.js。
所有原声片段取自 素材/视频/a16z_altman.mp4，字幕每屏起点直接锚定 Whisper 英文词级时间戳。
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_VIDEO = "素材/视频/a16z_altman.mp4"


def parts(s: str):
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


# (cut_id, src_start, src_end, [(rel_start_s, text_with_color_markup), ...])
CUTS = [
    (
        "c1",
        78.36,
        86.10,
        [
            (0.00, "OpenAI 刚联合{y|七家公司}，"),
            (2.24, "紧急呼吁加速切换"),
            (3.86, "{o|后量子加密}。"),
            (5.25, "为什么偏偏是{y|现在}？"),
            (6.10, "你们想通过这份声明，"),
            (6.76, "向外界传递什么信号？"),
        ],
    ),
    (
        "c2",
        93.88,
        107.45,
        [
            (0.00, "很明显，"),
            (0.60, "AI 的{o|数学能力}在狂飙，"),
            (2.96, "而且这股势头还会继续。"),
            (4.64, "全球会有大批模型"),
            (6.58, "变得极度擅长数学。"),
            (7.60, "一旦数学能力足够强，"),
            (9.44, "它们就会在现有加密体系里，"),
            (11.30, "挖出{o|严重漏洞}。"),
        ],
    ),
    (
        "c3a",
        707.18,
        715.02,
        [
            (0.00, "说白了，现在的加密，"),
            (1.50, "只是压在{y|人类智力极限}上。"),
            (3.10, "我们从没证明过它绝对安全，"),
            (5.10, "只是还没算出怎么破解它。"),
        ],
    ),
    (
        "c3b",
        726.58,
        734.90,
        [
            (0.00, "但如果旧系统{o|先被攻破}，"),
            (5.38, "新系统却来不及铺开，"),
            (7.42, "那麻烦就大了。"),
        ],
    ),
    (
        "c4",
        738.42,
        750.58,
        [
            (0.00, "核心就是{o|时间压缩}的问题。"),
            (3.62, "机器跑在“机器时间”里，"),
            (5.84, "人类却还得按“人类时间”运转。"),
            (7.42, "两边节奏一错位，"),
            (9.52, "方方面面都会非常棘手。"),
        ],
    ),
    (
        "c5",
        408.88,
        430.85,
        [
            (0.00, "这也是为什么我们开始谈，"),
            (3.76, "社会需要给 AI 划一条{g|智力上限}，"),
            (7.20, "限制它比人类聪明多少。"),
            (11.22, "这样我们才跟得上变化，"),
            (14.58, "还能推演出未来的走向。"),
            (17.46, "一旦超出了我们的理解范围，"),
            (20.16, "往往也就更难{o|被控制}了。"),
        ],
    ),
    (
        "c6a",
        588.98,
        607.62,
        [
            (0.00, "我天生就是个{y|技术加速派}。"),
            (1.96, "让我站出来说，"),
            (5.04, "不想让技术越快越好，"),
            (7.34, "反而想给它套个上限、"),
            (9.24, "不准越线，"),
            (10.64, "这其实挺难受的，"),
            (12.24, "也是一个令人遗憾的结论。"),
            (14.46, "但我更在乎的是，"),
            (16.30, "人类还能继续繁荣，"),
            (17.44, "并把未来抓在{g|自己手里}。"),
        ],
    ),
    (
        "c6b",
        614.68,
        628.48,
        [
            (0.00, "真要按下按钮、"),
            (2.90, "启动全面自我进化，"),
            (4.20, "要我说“对人类绝不会出事”，"),
            (6.10, "我的把握其实{o|并不算高}。"),
            (8.54, "所以各家必须定下{g|共同上限}，"),
            (11.46, "管住它能跑多快、走多远。"),
        ],
    ),
]


def main():
    out = []
    t = 0.20  # 0.20s lead-in breathing room
    max_len = 0
    total_screens = 0
    for idx, (cid, a, b, caps) in enumerate(CUTS):
        if idx > 0:
            t += 0.25  # 0.25s breath gap between cuts
        d = round(b - a, 2)
        scr = []
        for i, (r_start, txt) in enumerate(caps):
            ln = plain_len(txt)
            max_len = max(max_len, ln)
            assert ln <= 14, f"{cid} screen {i} exceeds 14 chars ({ln}): {txt}"
            r_end = caps[i + 1][0] if i + 1 < len(caps) else d
            assert r_end > r_start, f"{cid} non-monotonic screen {i}: {r_start} >= {r_end}"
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
    print(f"TIMELINE_OK TOTAL={TOTAL}s ({round(TOTAL*30)} frames) | clips={len(out)} | screens={total_screens} | max_len={max_len}")
    print(" ".join(f"{L['n']}=[{L['s']},{L['e']}]" for L in out))


if __name__ == "__main__":
    main()
