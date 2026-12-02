"""生成全片时间轴与语义锚点 API（跨平台通用版）：
读取 tts/meta.json 与 tts/words.json，按 SC 分屏配置（一屏 ≤14 字，支持 {o|词} {g|词} {y|词} {c|词} {p|词} 关键词上色；
若未手动配置某句的 SC，支持按标点自动切 ≤14 字短屏），校验拼音覆盖率 ≥85%，输出：
  - tts/timeline.json
  - film/timeline.js （导出 TL, TOTAL, SN(n), S(n), E(n), T0(n,k), CE(n,k), AT(n,'词')）
"""
from __future__ import annotations

import difflib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import ROOT
from pypinyin import lazy_pinyin

os.chdir(ROOT)

# 每句手动切屏配置（推荐按逗号切，每屏 ≤14 字，用 {o|关键词} {g|关键词} {y|关键词} 上色；未配置的句子会自动按标点切屏）
SC: dict[int, list[str]] = {
    # 1: ['第一句前半，', '后半{o|重点词}。'],
}

# 段落首句集合（这些句子前停顿 0.32s，普通句间停顿 0.22s）
PARA: set[int] = set()

# 可选：在某句后穿插访谈/发布会原声片段 { 句号: ('clip_id', '素材/视频/xxx.mp4', 起秒, 止秒, [(相对秒, '原声字幕'), ...]) }
CLIPS: dict = {}

# 与 tools/tts.py 保持一致的读音替换表
SAY = ()

# Whisper 将汉字读音识别成阿拉伯数字时的局部纠偏表：{ 句号: [('31', '三点一'), ('10', '十')] }
NUMS: dict[int, list[tuple[str, str]]] = {}

clean = lambda s: re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", s)
plain = lambda s: re.sub(r"\{[cpyog]\|(.*?)\}", r"\1", s)
py1 = lambda x: [lazy_pinyin(c)[0].lower() for c in x]


def tosay(s: str) -> str:
    for a, b in SAY:
        s = s.replace(a, b)
    return s


def parts(s: str) -> list[list[str]]:
    out = []
    pos = 0
    for m in re.finditer(r"\{([cpyog])\|(.*?)\}", s):
        if m.start() > pos:
            out.append([s[pos:m.start()], ""])
        out.append([m.group(2), m.group(1)])
        pos = m.end()
    if pos < len(s):
        out.append([s[pos:], ""])
    return out


def _tokenize_atomic(seg: str) -> list[str]:
    """将文本按不可拆分的原子块切分：优先保护 SAY 词条、{tag|词} 标记、英文/数字词，防止硬切劈断词汇。"""
    pats = [re.escape(a) for a, _ in sorted(SAY, key=lambda x: len(x[0]), reverse=True) if a]
    pats += [r"\{[cpyog]\|.*?\}", r"[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*", r"."]
    return re.findall("|".join(pats), seg)


def auto_split_screens(text: str, max_chars: int = 14) -> list[str]:
    """当 SC 未配置某句时，按逗号/分号/冒号/句号自动切成 ≤14 字的字幕屏（不拆分英文词与 SAY 词条）。"""
    segs = re.split(r"(?<=[，,；;：:。！？!?…])", text)
    segs = [x.strip() for x in segs if x.strip()]
    merged: list[str] = []
    for seg in segs:
        if merged and len(clean(plain(merged[-1] + seg))) <= max_chars and not re.search(r"[。！？!?]$", merged[-1]):
            merged[-1] += seg
        elif len(clean(plain(seg))) <= max_chars + 2:
            merged.append(seg)
        else:
            # 按原子词块累积切分，避免截断英文词或 SAY 替换词
            cur = ""
            for tk in _tokenize_atomic(seg):
                if cur and len(clean(plain(cur + tk))) > max_chars:
                    merged.append(cur.strip())
                    cur = tk.lstrip()
                else:
                    cur += tk
            if cur.strip():
                merged.append(cur.strip())
    return merged or [text]


def align(say_text: str, ws: list[dict], dur: float, num_rules=()):
    ref = clean(say_text)
    asr = ""
    tm: list[float] = []
    for w in ws:
        c = clean(w["w"])
        asr += c
        for k in range(len(c)):
            tm.append(w["s"] + (w["e"] - w["s"]) * k / max(len(c), 1))
    for d, z in num_rules:
        i = asr.find(d)
        while i >= 0:
            t0 = tm[i]
            t1 = tm[i + len(d)] if i + len(d) < len(tm) else dur
            asr = asr[:i] + z + asr[i + len(d):]
            tm[i:i + len(d)] = [t0 + (t1 - t0) * k / len(z) for k in range(len(z))]
            i = asr.find(d, i + len(z))

    blocks = difflib.SequenceMatcher(None, py1(ref), py1(asr), autojunk=False).get_matching_blocks()
    cover = sum(b.size for b in blocks) / max(len(ref), 1)
    assert cover >= 0.85, ("逐字对时覆盖率低于 85%，字幕可能错位，请检查 SAY 或 NUMS 配置", say_text, round(cover, 3), asr)

    T: list[float | None] = [None] * (len(ref) + 1)
    for a, b, length in blocks:
        for k in range(length):
            if b + k < len(tm):
                T[a + k] = tm[b + k]
    T[0] = T[0] if T[0] is not None else 0.0
    T[-1] = dur
    idx = [i for i, x in enumerate(T) if x is not None]
    for a, b in zip(idx, idx[1:]):
        for i in range(a + 1, b):
            T[i] = T[a] + (T[b] - T[a]) * (i - a) / (b - a)
    return ref, [float(x) for x in T]


def main():
    meta = json.loads(Path("tts/meta.json").read_text(encoding="utf-8"))
    words = json.loads(Path("tts/words.json").read_text(encoding="utf-8"))
    words_by_n = {w["n"]: w for w in words}

    out = []
    t = 0.20
    prev_m = None
    for k, m in enumerate(meta):
        n = m["n"]
        if k > 0:
            contiguous_whole = (
                prev_m is not None
                and prev_m.get("mode") == "whole"
                and m.get("mode") == "whole"
                and prev_m.get("full_file") == m.get("full_file")
                and prev_m["n"] not in CLIPS
            )
            if not contiguous_whole:
                t += 0.32 if n in PARA else 0.22
        ref, T = align(m["say"], words_by_n[n]["words"], m["dur"], NUMS.get(n, ()))
        screens = SC.get(n) or auto_split_screens(m["text"])
        pos = 0
        scr = []
        for s in screens:
            c = clean(tosay(plain(s)))
            L = len(c)
            assert ref[pos:pos + L] == c, (
                f"第 {n} 句 SC 切屏文字与原稿不一致",
                s,
                f"期望片段: {ref[pos:pos + L]}",
                f"实际片段: {c}",
            )
            scr.append({"t": round(t + T[pos], 2), "e": round(t + T[pos + L], 2), "p": parts(s)})
            pos += L
            if len(clean(plain(s))) > 14:
                print(f"[提醒] 第 {n} 句单屏超过 14 字 ({len(clean(plain(s)))}字): {plain(s)}")
        assert pos == len(ref), (f"第 {n} 句 SC 未覆盖整句全文", pos, len(ref))
        scr[0]["t"] = round(t, 2)
        entry = {
            "n": n,
            "s": round(t, 2),
            "e": round(t + m["dur"], 2),
            "scr": scr,
            "ref": ref,
            "raw": clean(m["text"]),
            "ct": [round(x, 3) for x in T],
            "base": round(t, 3),
            "file": m["file"],
        }
        if m.get("mode") == "whole" and m.get("full_file"):
            entry.update({
                "mode": "whole",
                "full_file": m["full_file"],
                "full_ss": m["full_ss"],
                "full_to": m["full_to"],
            })
        out.append(entry)
        prev_m = m
        t += m["dur"]
        if n in CLIPS:
            key, src, a, b, caps = CLIPS[n]
            t += 0.30
            d = round(b - a, 2)
            c_scr = [
                {"t": round(t + r, 2), "e": round(t + (caps[i + 1][0] if i + 1 < len(caps) else d), 2), "p": parts(x)}
                for i, (r, x) in enumerate(caps)
            ]
            out.append({"n": key, "s": round(t, 2), "e": round(t + d, 2), "scr": c_scr, "ref": "", "raw": "", "ct": [], "base": round(t, 3), "clip": [a, b], "src": src})
            t += d + 0.30

    TOTAL = round(out[-1]["e"] + 1.4, 2)
    Path("tts/timeline.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    Path("film").mkdir(exist_ok=True)
    js = (
        "// 由 tools/gen_timeline.py 自动生成，请勿手改\n"
        f"const TL = {json.dumps(out, ensure_ascii=False)};\n"
        f"const TOTAL = {TOTAL};\n"
        "const SN=n=>TL.find(L=>L.n===n),S=n=>SN(n).s,E=n=>SN(n).e,T0=(n,k=0)=>SN(n).scr[k].t,CE=(n,k=0)=>SN(n).scr[k].e;\n"
        "function AT(n,w){const L=SN(n),q=String(w).replace(/[^\\u4e00-\\u9fffA-Za-z0-9]/g,'');let i=L.ref.indexOf(q);"
        "if(i<0&&L.raw){const j=L.raw.indexOf(q);if(j>=0)i=Math.min(L.ct.length-1,Math.round(j*L.ref.length/Math.max(1,L.raw.length)));}"
        "if(i<0)throw new Error('AT 未找到词: '+n+' '+w);return L.base+L.ct[i];}\n"
        "window.TL=TL;window.TOTAL=TOTAL;window.SN=SN;window.S=S;window.E=E;window.T0=T0;window.CE=CE;window.AT=AT;\n"
    )
    Path("film/timeline.js").write_text(js, encoding="utf-8")
    print(f"TOTAL {TOTAL}s | frames {round(TOTAL * 30)} (@30fps)")
    print(" ".join(f"{L['n']}:{L['s']}" for L in out))


if __name__ == "__main__":
    main()
