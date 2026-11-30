"""逐字对时（跨平台增强版）：
1. 默认优先使用 faster-whisper 三阶识别（无提示词 -> 中性提示词 -> 原文提示词）+ pypinyin 逐字拼音比对。
2. 若当前处于无网沙盒且本地尚未缓存 Whisper 模型：
   - 若存在 tts/NN.edge_words.json（Edge-TTS 原生 WordBoundary 时间戳），自动使用该词边界；
   - 否则按标点停顿权重对字符时长做平滑插值兜底（并打印提示），保证流程不中断。
用法:
  python tools/words_all.py              # 识别全部句子
  python tools/words_all.py 3 16         # 只重做指定句号
  python tools/words_all.py --mode auto  # auto | whisper | edge | proportional
"""
import argparse
import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FF, ROOT, WHISPER
from pypinyin import lazy_pinyin

os.chdir(ROOT)

NUM = (("2026", "二零二六"), ("2027", "二零二七"), ("2025", "二零二五"))


def norm(s: str) -> str:
    for a, b in NUM:
        s = s.replace(a, b)
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", s)


def py(x: str) -> list[str]:
    return [lazy_pinyin(c)[0].lower() for c in x]


def judge(ref: str, ws: list[dict]) -> tuple[float, list]:
    a = py(norm(ref))
    b = py(norm("".join(x["w"] for x in ws)))
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    score = sum(x.size for x in sm.get_matching_blocks()) / max(len(a), 1)
    diffs = [(t, "".join(a[i:j]), "".join(b[k:l])) for t, i, j, k, l in sm.get_opcodes() if t != "equal"]
    return score, diffs


def _proportional_words(text: str, total_dur: float) -> list[dict]:
    """离线无模型时的标点加权字符级时间戳插值兜底。"""
    tokens = re.findall(r"[A-Za-z0-9.+-]+|[\u4e00-\u9fff]|[^\s]", text)
    weights = []
    is_word = []
    for tk in tokens:
        if re.match(r"^[，、,；;：:]$", tk):
            weights.append(1.45)
            is_word.append(False)
        elif re.match(r"^[。！？!?…—]$", tk):
            weights.append(1.8)
            is_word.append(False)
        elif re.match(r"^[A-Za-z0-9.+-]+$", tk):
            weights.append(max(1.2, len(tk) * 0.45))
            is_word.append(True)
        elif re.match(r"^[\u4e00-\u9fff]$", tk):
            weights.append(1.0)
            is_word.append(True)
        else:
            weights.append(0.15)
            is_word.append(False)
    tot_w = sum(weights) or 1.0
    usable = max(0.05, total_dur - 0.04)
    cur = 0.02
    out = []
    for tk, w, keep in zip(tokens, weights, is_word):
        dt = usable * (w / tot_w)
        if keep:
            out.append({"w": tk, "s": round(cur, 3), "e": round(min(total_dur, cur + dt), 3)})
        cur += dt
    return out


def _try_load_whisper(mode: str):
    if mode in ("edge", "proportional"):
        return None
    from faster_whisper import WhisperModel

    local_only = False
    # 先尝试本地已缓存模型避免无网重试卡顿，若 mode=='whisper' 则允许联网下载
    try:
        return WhisperModel(WHISPER, device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True)
    except Exception:
        if mode == "whisper":
            return WhisperModel(WHISPER, device="cpu", compute_type="int8", cpu_threads=4)
        try:
            return WhisperModel(WHISPER, device="cpu", compute_type="int8", cpu_threads=4)
        except Exception as e:
            print(f"[提示] faster-whisper 模型({WHISPER})未缓存且当前无法联网下载 ({e})，自动切换至 Edge 词边界 / 字符权重对齐。", flush=True)
            return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("indices", nargs="*", type=int)
    ap.add_argument("--mode", choices=["auto", "whisper", "edge", "proportional"], default="auto")
    args = ap.parse_args()

    meta = json.loads(Path("tts/meta.json").read_text(encoding="utf-8"))
    only = set(args.indices)
    old = {}
    if Path("tts/words.json").is_file():
        try:
            old = {x["n"]: x for x in json.loads(Path("tts/words.json").read_text(encoding="utf-8"))}
        except Exception:
            pass

    model = _try_load_whisper(args.mode)

    def run_whisper(audio_file: str, **kw) -> list[dict]:
        raw = subprocess.run(
            [FF, "-v", "error", "-i", audio_file, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
            capture_output=True, check=True,
        ).stdout
        pcm = np.frombuffer(raw, np.float32)
        segs, _ = model.transcribe(
            pcm,
            language="zh",
            word_timestamps=True,
            vad_filter=False,
            condition_on_previous_text=False,
            **kw,
        )
        return [{"w": x.word, "s": round(x.start, 3), "e": round(x.end, 3)} for s in segs for x in (s.words or [])]

    out = []
    for r in meta:
        n = r["n"]
        if only and n not in only and n in old:
            out.append(old[n])
            continue

        if model is not None:
            best = None
            for tag, kw in (
                ("noprompt", {}),
                ("neutral", {"initial_prompt": "以下是普通话句子。"}),
                ("say", {"initial_prompt": r["say"]}),
            ):
                w = run_whisper(r["file"], **kw)
                sc, diff = judge(r["say"], w)
                print(f"{n:02d} [whisper:{tag}] match={sc:.2f} | {''.join(x['w'] for x in w)}", diff if diff else "", flush=True)
                if best is None or sc > best[0]:
                    best = (sc, f"whisper:{tag}", w, diff)
                if sc >= 0.90:
                    break
            out.append({"n": n, "words": best[2], "src": best[1], "match": round(best[0], 3), "diff": best[3]})
        else:
            eb = Path(f"tts/{n:02d}.edge_words.json")
            if args.mode != "proportional" and eb.is_file():
                w = json.loads(eb.read_text(encoding="utf-8"))
                sc, diff = judge(r["say"], w)
                if sc >= 0.85:
                    print(f"{n:02d} [edge_wb] match={sc:.2f} | {''.join(x['w'] for x in w)}", flush=True)
                    out.append({"n": n, "words": w, "src": "edge_wb", "match": round(sc, 3), "diff": diff})
                else:
                    w = _proportional_words(r["say"], r["dur"])
                    sc, diff = judge(r["say"], w)
                    print(f"{n:02d} [proportional] match={sc:.2f} | {r['say']}", flush=True)
                    out.append({"n": n, "words": w, "src": "proportional", "match": round(sc, 3), "diff": diff})
            else:
                w = _proportional_words(r["say"], r["dur"])
                sc, diff = judge(r["say"], w)
                print(f"{n:02d} [proportional] match={sc:.2f} | {r['say']}", flush=True)
                out.append({"n": n, "words": w, "src": "proportional", "match": round(sc, 3), "diff": diff})

        merged = out + [old[x] for x in sorted(old) if x > n]
        Path("tts/words.json").write_text(json.dumps(merged, ensure_ascii=False, indent=1), encoding="utf-8")

    low = [(x["n"], x["match"], x["src"]) for x in out if x.get("match", 1) < 0.95]
    print("WORDS_DONE low_match:", low, flush=True)


if __name__ == "__main__":
    main()
