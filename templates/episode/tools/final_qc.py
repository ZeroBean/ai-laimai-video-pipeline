"""成片字幕逐屏对时复核：从合成后的 MP4 反向抽音轨重新跑 Whisper 识别，与每屏字幕按拼音比对。
用法: python tools/final_qc.py 成片.mp4
"""
import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from pypinyin import lazy_pinyin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FF, ROOT, WHISPER

os.chdir(ROOT)

# 屏上写法 -> 口语读法替换（与 tts.py 的 SAY 保持一致）
NUM = ()


def norm(s: str) -> str:
    for a, b in NUM:
        s = s.replace(a, b)
    s = s.replace(" ", "")
    for a, b in (("2026", "二零二六"), ("2027", "二零二七"), ("200", "二百"), ("11", "十一"), ("10", "十"), ("8", "八"), ("7", "七"), ("6", "六"), ("4", "四")):
        s = s.replace(a, b)
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", s)


py = lambda x: [lazy_pinyin(c)[0].lower() for c in x]


def main():
    mp4 = Path(sys.argv[1]).resolve()
    qc_wav = ROOT / "film" / "out" / "qc.wav"
    qc_wav.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([FF, "-y", "-v", "error", "-i", str(mp4), "-ac", "1", "-ar", "16000", str(qc_wav)], check=True)

    from faster_whisper import WhisperModel

    try:
        m = WhisperModel(WHISPER, device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True)
    except Exception:
        try:
            m = WhisperModel(WHISPER, device="cpu", compute_type="int8", cpu_threads=4)
        except Exception as e:
            print(f"[final_qc] 本地未缓存 Whisper({WHISPER}) 且当前离线无法下载 ({e})；如需成片音轨二次 ASR 校验，请在联网模式下运行一次自动缓存模型。")
            return

    import numpy as np
    raw = subprocess.run([FF, "-v", "error", "-i", str(qc_wav), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    pcm = np.frombuffer(raw, np.float32)
    segs, _ = m.transcribe(pcm, language="zh", word_timestamps=True, vad_filter=False, condition_on_previous_text=False)
    ch = []
    for s in segs:
        for w in (s.words or []):
            c = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", w.word)
            for k, x in enumerate(c):
                ch.append((w.start + (w.end - w.start) * (k + 0.5) / len(c), x))

    bad = 0
    for L in json.loads(Path("tts/timeline.json").read_text(encoding="utf-8")):
        for i, s in enumerate(L["scr"]):
            want = norm("".join(p[0] for p in s["p"]))
            got = norm("".join(x for t, x in ch if s["t"] - 0.12 <= t < s["e"] + 0.12))
            r = difflib.SequenceMatcher(None, py(want), py(got), autojunk=False).ratio()
            ok = r >= 0.8
            bad += int(not ok)
            print(L["n"], i, s["t"], s["e"], "OK" if ok else "BAD", round(r, 2), want, "|", got, flush=True)
    print("QC_DONE bad", bad)


if __name__ == "__main__":
    main()
