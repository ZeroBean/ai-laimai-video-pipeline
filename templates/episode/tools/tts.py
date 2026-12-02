"""配音合成（跨平台多引擎自适应版，默认豆包 2.0 整篇连贯聊天口吻）：
自动读取最新版 <YYMMDD>文案V<N>.md（支持含 `## 口播正文` 的完整文案，向下兼容 文案_定稿.md），空行分段，一段=一句配音，
自动去除中文与数字/英文间的多余空格（防多读字），应用 SAY 读音映射表。

默认合成策略（--mode whole，推荐）：
  - 使用豆包语音合成 2.0（默认 zh_male_liufei_uranus_bigtts，语速 +12）+ 聊天故事语气指令（context_texts），
    整篇一次连贯合成输出 tts/full.mp3，保留跨句起伏、设问、反转与自然气口；
  - 自动用 faster-whisper 单遍对齐（离线无模型时回退静音谷检测）切出每句时间戳与 tts/01..NN.mp3，
    同步写入 tts/meta.json 与 tts/words.json（避免 words_all.py 重复跑 Whisper）；
  - 指定句号重配（如 `python tools/tts.py 3 16`）或显式 `--mode segment` 时，按单句合成并同样附带语气指令。

支持引擎优先级（--engine auto|doubao|edge|onecore）：
  1. doubao : 配置了 DOUBAO_SPEECH_KEY 时使用豆包 2.0（默认整篇连贯模式）
  2. edge   : 联网可用时使用微软神经网络语音（默认 zh-CN-YunxiNeural，语速 +18%）
  3. onecore: 完全离线/沙盒环境下自动回退 Windows OneCore 本地语音合成

用法:
  python tools/tts.py                       # 默认整篇连贯合成（豆包 2.0 刘飞 + 聊天语气 + 语速 12）
  python tools/tts.py 3 16                  # 仅局部重配第 3、16 句（其余句子保持整篇原音轨）
  python tools/tts.py --mode segment        # 强制逐段独立合成
  python tools/tts.py --rate 14 --ctx "..." # 自定义语速与语气指令
  python tools/tts.py --script 261130文案V2.md
  python tools/tts.py --force               # 强制重新合成
"""
from __future__ import annotations

import argparse
import asyncio
import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FF, FP, ROOT, WHISPER
import doubao_tts

os.chdir(ROOT)

DOUBAO_SPK = os.environ.get("DOUBAO_SPEAKER", "zh_male_liufei_uranus_bigtts")
DOUBAO_RATE = int(os.environ.get("DOUBAO_RATE", "12"))
DEFAULT_DOUBAO_CTX = (
    "用像懂行的朋友聊天讲科技故事的口吻，自然松弛、有抑扬顿挫，不要像播音腔或机械念稿。"
    "开场抛问题带好奇感，反问和反转处语气有明显起伏对比，讲到核心观点沉稳点破，结尾轻松问观众。"
)
DOUBAO_CTX = os.environ.get("DOUBAO_CONTEXT", DEFAULT_DOUBAO_CTX)
TTS_MODE = os.environ.get("TTS_MODE", "whole")

EDGE_SPK = os.environ.get("EDGE_SPEAKER", "zh-CN-YunxiNeural")
EDGE_RATE = os.environ.get("EDGE_RATE", "+18%")
ONECORE_SPK = os.environ.get("ONECORE_SPEAKER", "Yaoyao")
ONECORE_RATE = os.environ.get("ONECORE_RATE", "+15%")

# 专有名词、型号、月份读法替换表（与 gen_timeline.py 保持一致）
SAY = ()   # 示例: (('H200', 'H二百'), ('Qwen3.8-Max', 'Qwen三点八 Max'), ('6 月', '六月'))


def say(s: str) -> str:
    for a, b in SAY:
        s = s.replace(a, b)
    s = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff0-9A-Za-z])|(?<=[0-9A-Za-z])\s+(?=[\u4e00-\u9fff])", "", s)
    s = re.sub(r"\s+([，。！？；：、])", r"\1", s)
    return s


def dur(f: str) -> float:
    r = subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip():
        return float(r.stdout.strip())
    r2 = subprocess.run([FF, "-i", f], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r2.stderr)
    if not m:
        raise RuntimeError(f"无法读取音频时长: {f}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


async def _edge_synth(text: str, raw_mp3: str, wb_json: str):
    import edge_tts

    comm = edge_tts.Communicate(text, EDGE_SPK, rate=EDGE_RATE, boundary="WordBoundary")
    audio = bytearray()
    words = []
    async for chunk in comm.stream():
        t = chunk.get("type")
        if t == "audio":
            audio.extend(chunk["data"])
        elif t == "WordBoundary":
            off = chunk["offset"] / 10_000_000.0
            d = chunk["duration"] / 10_000_000.0
            words.append({"w": chunk["text"], "s": round(off, 3), "e": round(off + d, 3)})
    if not audio:
        raise RuntimeError("Edge-TTS 未返回音频数据")
    Path(raw_mp3).write_bytes(bytes(audio))
    Path(wb_json).write_text(json.dumps(words, ensure_ascii=False, indent=1), encoding="utf-8")


def _onecore_synth(text: str, raw_wav: str):
    if sys.platform != "win32":
        raise RuntimeError("onecore 本地语音引擎仅支持 Windows 平台")
    ps_code = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime] | Out-Null
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [type]$t) { $task = $asTaskGeneric.MakeGenericMethod($t).Invoke($null, @($op)); $task.Wait(-1) | Out-Null; $task.Result }
$synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$v = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.DisplayName -match $env:TTS_SPK -or $_.Language -match 'zh' } | Select-Object -First 1
if ($v) { $synth.Voice = $v }
$escaped = [System.Security.SecurityElement]::Escape($env:TTS_TEXT)
$rateEsc = [System.Security.SecurityElement]::Escape($env:TTS_RATE)
$ssml = "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='zh-CN'><prosody rate='$rateEsc'>$escaped</prosody></speak>"
$stream = Await ($synth.SynthesizeSsmlToStreamAsync($ssml)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
$fs = [System.IO.File]::Create($env:TTS_OUT)
$src = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream)
$src.CopyTo($fs); $fs.Close(); $src.Close()
"""
    env = os.environ.copy()
    env.update({
        "TTS_TEXT": text,
        "TTS_OUT": str(Path(raw_wav).resolve()),
        "TTS_SPK": ONECORE_SPK,
        "TTS_RATE": ONECORE_RATE,
    })
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_code], env=env, check=True)


def _trim_silence(raw_audio: str, out_mp3: str) -> float:
    """切除首尾静音，并返回切掉的开头时长（用于校准 Edge WordBoundary 偏移）。"""
    d_raw = dur(raw_audio)
    tmp_head = out_mp3 + ".head.wav"
    subprocess.run(
        [FF, "-y", "-v", "error", "-i", raw_audio, "-af", "silenceremove=start_periods=1:start_threshold=-52dB", tmp_head],
        check=True,
    )
    d_after_head = dur(tmp_head)
    head_cut = max(0.0, d_raw - d_after_head)
    subprocess.run(
        [
            FF, "-y", "-v", "error", "-i", tmp_head,
            "-af", "areverse,silenceremove=start_periods=1:start_threshold=-48dB,areverse",
            "-ar", "48000", "-b:a", "192k", out_mp3,
        ],
        check=True,
    )
    Path(tmp_head).unlink(missing_ok=True)
    return head_cut


def _clean_alnum(s: str) -> str:
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", s)


def _interp_times(arr: list[float | None], t_first: float, t_last: float) -> list[float]:
    res = list(arr)
    if res[0] is None:
        res[0] = t_first
    if res[-1] is None:
        res[-1] = t_last
    idx = [i for i, x in enumerate(res) if x is not None]
    for a, b in zip(idx, idx[1:]):
        for i in range(a + 1, b):
            res[i] = res[a] + (res[b] - res[a]) * (i - a) / (b - a)
    return [float(x) for x in res]


def _align_whole_with_whisper(full_mp3: str, spoken_list: list[str], total_dur: float):
    """用 faster-whisper 单遍识别整篇音频，精确对齐每段起止边界与逐字时间戳。"""
    try:
        import numpy as np
        from faster_whisper import WhisperModel
        from pypinyin import lazy_pinyin
    except Exception:
        return None, None

    model = None
    for local_only in (True, False):
        try:
            model = WhisperModel(WHISPER, device="cpu", compute_type="int8", cpu_threads=4, local_files_only=local_only)
            break
        except Exception:
            continue
    if model is None:
        return None, None

    raw = subprocess.run(
        [FF, "-v", "error", "-i", full_mp3, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    pcm = np.frombuffer(raw, np.float32)

    def _run_asr(prompt: str) -> list[dict]:
        segs, _ = model.transcribe(
            pcm,
            language="zh",
            word_timestamps=True,
            vad_filter=False,
            condition_on_previous_text=True,
            initial_prompt=prompt,
        )
        return [{"w": x.word, "s": round(float(x.start), 3), "e": round(float(x.end), 3)} for s in segs for x in (s.words or [])]

    py1 = lambda x: [lazy_pinyin(c)[0].lower() for c in x]
    refs = [_clean_alnum(t) for t in spoken_list]
    full_ref = "".join(refs)
    full_ref_py = py1(full_ref)

    best = None
    for tag, prompt in (
        ("neutral", "以下是普通话口播文案。"),
        ("text", "".join(spoken_list)[:220]),
    ):
        ws = _run_asr(prompt)
        asr = ""
        tm_s: list[float] = []
        tm_e: list[float] = []
        for w in ws:
            c = _clean_alnum(w["w"])
            asr += c
            for k in range(len(c)):
                s_k = w["s"] + (w["e"] - w["s"]) * k / max(len(c), 1)
                e_k = w["s"] + (w["e"] - w["s"]) * (k + 1) / max(len(c), 1)
                tm_s.append(s_k)
                tm_e.append(e_k)
        blocks = difflib.SequenceMatcher(None, full_ref_py, py1(asr), autojunk=False).get_matching_blocks()
        cover = sum(b.size for b in blocks) / max(len(full_ref), 1)
        if best is None or cover > best[0]:
            best = (cover, tag, ws, blocks, tm_s, tm_e)
        if cover >= 0.88:
            break

    cover, tag, ws, blocks, tm_s, tm_e = best
    print(f"[tts/whole] Whisper 单遍对齐覆盖率={cover:.3f} ({tag}, {len(ws)} 词)", flush=True)
    if cover < 0.72:
        return None, None

    ts: list[float | None] = [None] * len(full_ref)
    te: list[float | None] = [None] * len(full_ref)
    for a, b, ln in blocks:
        for k in range(ln):
            if b + k < len(tm_s):
                ts[a + k] = tm_s[b + k]
                te[a + k] = tm_e[b + k]
    ts_f = _interp_times(ts, 0.0, total_dur)
    te_f = _interp_times(te, 0.0, total_dur)

    # 提取每段纯语音起止时刻
    speech_spans: list[tuple[float, float]] = []
    pos = 0
    for r in refs:
        L = max(len(r), 1)
        s0 = ts_f[pos] if pos < len(ts_f) else total_dur
        e0 = te_f[min(pos + L - 1, len(te_f) - 1)]
        speech_spans.append((s0, max(s0 + 0.05, e0)))
        pos += len(r)

    # 在相邻段落的自然气口中落刀：让下一句在真正开口前 30ms 起跳，上句自然保留尾气口
    n_p = len(spoken_list)
    cuts = [0.0]
    for i in range(n_p - 1):
        e_prev = speech_spans[i][1]
        s_next = speech_spans[i + 1][0]
        if s_next > e_prev + 0.04:
            cut = max(e_prev + 0.01, s_next - 0.03)
        else:
            cut = (e_prev + s_next) / 2.0
        lo = cuts[-1] + 0.08
        hi = max(lo, total_dur - 0.08 * (n_p - 1 - i))
        cuts.append(round(min(hi, max(lo, cut)), 3))
    cuts.append(round(total_dur, 3))

    # 同步生成 tts/words.json 数据（供 words_all.py 直接复用，省去重复跑 Whisper）
    words_out = []
    pos = 0
    for i, (spoken, r) in enumerate(zip(spoken_list, refs)):
        ss_i, to_i = cuts[i], cuts[i + 1]
        dur_i = max(0.05, round(to_i - ss_i, 3))
        para_ws = []
        for w in ws:
            mid = 0.5 * (w["s"] + w["e"])
            if (i == 0 and mid < to_i) or (i == n_p - 1 and mid >= ss_i) or (ss_i <= mid < to_i):
                s_rel = max(0.0, round(w["s"] - ss_i, 3))
                e_rel = min(dur_i, max(s_rel + 0.01, round(w["e"] - ss_i, 3)))
                para_ws.append({"w": w["w"], "s": s_rel, "e": e_rel})

        a_py = py1(r)
        b_py = py1(_clean_alnum("".join(x["w"] for x in para_ws)))
        sm = difflib.SequenceMatcher(None, a_py, b_py, autojunk=False)
        sc = sum(x.size for x in sm.get_matching_blocks()) / max(len(a_py), 1)
        diffs = [(t, "".join(a_py[i0:j0]), "".join(b_py[k0:l0])) for t, i0, j0, k0, l0 in sm.get_opcodes() if t != "equal"]

        # 若某句边界被 Whisper 粘连导致该句匹配率偏低，用全局字符对齐结果补齐该句逐字时间
        if sc < 0.86 and len(r) > 0:
            char_ws = []
            for ci, ch in enumerate(r):
                s_rel = max(0.0, round(ts_f[pos + ci] - ss_i, 3))
                e_rel = min(dur_i, max(s_rel + 0.01, round(te_f[pos + ci] - ss_i, 3)))
                char_ws.append({"w": ch, "s": s_rel, "e": e_rel})
            para_ws = char_ws
            sc = 1.0
            diffs = []

        words_out.append({
            "n": i + 1,
            "words": para_ws,
            "src": f"whisper:whole:{tag}",
            "match": round(sc, 3),
            "diff": diffs,
            "say": spoken,
            "full_file": full_mp3,
            "full_ss": ss_i,
            "full_to": to_i,
        })
        pos += len(r)

    return [(cuts[i], cuts[i + 1]) for i in range(n_p)], words_out


def _align_whole_with_silence(full_mp3: str, spoken_list: list[str], total_dur: float) -> list[tuple[float, float]]:
    """无 Whisper 缓存时的轻量兜底：用 FFmpeg silencedetect 结合字数比例动态规划切句。"""
    r = subprocess.run(
        [FF, "-i", full_mp3, "-af", "silencedetect=noise=-42dB:d=0.14", "-f", "null", "-"],
        capture_output=True,
        text=True,
    ).stderr
    starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", r)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", r)]
    mids = [round(max(s + 0.01, e - 0.03), 3) for s, e in zip(starts, ends) if 0.2 < e < total_dur - 0.2]

    weights = [max(2.0, float(len(_clean_alnum(t))) + 1.5 * len(re.findall(r"[，,；;：:。！？!?]", t))) for t in spoken_list]
    tot_w = sum(weights) or 1.0
    cum = []
    acc = 0.0
    for w in weights[:-1]:
        acc += w
        cum.append(total_dur * acc / tot_w)

    cuts = [0.0]
    used_idx = 0
    for idx_b, target in enumerate(cum):
        best_t = target
        best_dist = 1.8  # 只吸附距预期 1.8s 内的真实静音谷
        best_j = None
        for j in range(used_idx, len(mids)):
            cand = mids[j]
            if cand <= cuts[-1] + 0.25:
                continue
            d = abs(cand - target)
            if d < best_dist:
                best_dist = d
                best_t = cand
                best_j = j
        if best_j is not None:
            used_idx = best_j + 1
        lo = cuts[-1] + 0.12
        hi = max(lo, total_dur - 0.12 * (len(cum) - idx_b))
        cuts.append(round(min(hi, max(lo, best_t)), 3))
    cuts.append(round(total_dur, 3))
    print(f"[tts/whole] 未检测到可用 Whisper 缓存，已用静音谷+字数比例切分 {len(spoken_list)} 句（共 {len(mids)} 处气口）", flush=True)
    return [(cuts[i], cuts[i + 1]) for i in range(len(spoken_list))]


def _slice_from_full(full_mp3: str, ss: float, to: float, out_mp3: str):
    subprocess.run(
        [
            FF, "-y", "-v", "error",
            "-ss", f"{ss:.3f}", "-to", f"{to:.3f}", "-i", full_mp3,
            "-ar", "48000", "-b:a", "192k", out_mp3,
        ],
        check=True,
    )


def synth_one(n: int, text: str, engine: str, rate: int, ctx: str | None) -> tuple[str, str]:
    mp3 = f"tts/{n:02d}.mp3"
    wb_path = Path(f"tts/{n:02d}.edge_words.json")
    wb_path.unlink(missing_ok=True)

    if engine != "auto":
        order = [engine]
    else:
        order = (["doubao"] if os.environ.get("DOUBAO_SPEECH_KEY") else []) + ["edge"] + (["onecore"] if sys.platform == "win32" else [])
    last_err = None
    for eng in order:
        try:
            if eng == "doubao":
                raw = f"tts/{n:02d}_raw.mp3"
                doubao_tts.tts(text, DOUBAO_SPK, raw, rate=rate, ctx=ctx)
                _trim_silence(raw, mp3)
                Path(raw).unlink(missing_ok=True)
                return mp3, "doubao"
            elif eng == "edge":
                raw = f"tts/{n:02d}_raw.mp3"
                asyncio.run(_edge_synth(text, raw, str(wb_path)))
                head_cut = _trim_silence(raw, mp3)
                Path(raw).unlink(missing_ok=True)
                d_final = dur(mp3)
                if wb_path.is_file():
                    wbs = json.loads(wb_path.read_text(encoding="utf-8"))
                    shifted = []
                    for w in wbs:
                        s0 = max(0.0, round(w["s"] - head_cut, 3))
                        e0 = min(round(d_final, 3), max(s0 + 0.02, round(w["e"] - head_cut, 3)))
                        shifted.append({"w": w["w"], "s": s0, "e": e0})
                    wb_path.write_text(json.dumps(shifted, ensure_ascii=False, indent=1), encoding="utf-8")
                return mp3, "edge"
            elif eng == "onecore":
                raw = f"tts/{n:02d}_raw.wav"
                _onecore_synth(text, raw)
                _trim_silence(raw, mp3)
                Path(raw).unlink(missing_ok=True)
                return mp3, "onecore"
        except Exception as e:
            last_err = e
            for p in (f"tts/{n:02d}_raw.mp3", f"tts/{n:02d}_raw.wav"):
                Path(p).unlink(missing_ok=True)
            if engine != "auto":
                raise
    raise RuntimeError(f"第 {n} 句所有配音引擎均失败: {last_err}")


SCRIPT_RE = re.compile(r"^(\d{6})文案[Vv](\d+)\.md$")


def _find_script(explicit: str | None = None) -> Path:
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise SystemExit(f"未找到指定文案文件：{p}")
        return p
    dated = []
    for f in Path(".").iterdir():
        if f.is_file():
            m = SCRIPT_RE.match(f.name)
            if m:
                dated.append((int(m.group(1)), int(m.group(2)), f))
    if dated:
        dated.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return dated[0][2]
    legacy = Path("文案_定稿.md")
    if legacy.is_file():
        return legacy
    raise SystemExit("未找到正文文案（<YYMMDD>文案V<N>.md 或 文案_定稿.md），请先完成文案定稿。")


def _extract_body(text: str) -> list[str]:
    m = re.search(r"(?m)^##\s*口播正文[^\n]*\n", text)
    if m:
        rest = text[m.end():]
        next_h = re.search(r"(?m)^##\s+", rest)
        body = rest[:next_h.start()] if next_h else rest
    else:
        body = text

    paras = []
    for p in re.split(r"\n\s*\n", body):
        p = p.strip()
        if (
            not p
            or p.startswith("#")
            or p.startswith(">")
            or re.fullmatch(r"[-*_]{3,}", p)
            or (p.startswith("（") and p.endswith("）") and len(p) < 80)
        ):
            continue
        paras.append(re.sub(r"\s*\n\s*", "", p))
    return paras


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("indices", nargs="*", type=int, help="仅局部重配指定句号（从 1 开始）")
    ap.add_argument("--script", default=None, help="指定正文文件路径（默认自动读取最新 <YYMMDD>文案V<N>.md，向下兼容 文案_定稿.md）")
    ap.add_argument("--engine", choices=["auto", "doubao", "edge", "onecore"], default=os.environ.get("TTS_ENGINE", "auto"))
    ap.add_argument("--mode", choices=["whole", "segment"], default=TTS_MODE, help="whole=整篇连贯合成（默认，推荐）；segment=逐段独立合成")
    ap.add_argument("--rate", type=int, default=DOUBAO_RATE, help=f"豆包语速（默认 {DOUBAO_RATE}）")
    ap.add_argument("--ctx", default=DOUBAO_CTX, help="豆包 2.0 语气指令 context_texts（传空字符串可关闭）")
    ap.add_argument("--force", action="store_true", help="强制全部重新合成")
    args = ap.parse_args()

    ctx_val: str | None = args.ctx.strip() if args.ctx else None

    Path("tts").mkdir(exist_ok=True)
    doc = _find_script(args.script)
    print(f"[tts] 读取正文: {doc.name}", flush=True)
    paras = _extract_body(doc.read_text(encoding="utf-8"))

    if not paras:
        raise SystemExit(f"{doc.name} 中没有有效口播段落。")

    spoken_list = [say(p) for p in paras]
    only = set(args.indices)
    old_meta: dict[int, dict] = {}
    if Path("tts/meta.json").is_file():
        try:
            old_meta = {x["n"]: x for x in json.loads(Path("tts/meta.json").read_text(encoding="utf-8"))}
        except Exception:
            pass

    can_doubao = args.engine == "doubao" or (args.engine == "auto" and bool(os.environ.get("DOUBAO_SPEECH_KEY")))
    use_whole = (args.mode == "whole") and (not only) and can_doubao

    if use_whole:
        full_mp3 = "tts/full.mp3"
        cache_ok = (
            not args.force
            and Path(full_mp3).is_file()
            and Path(full_mp3).stat().st_size > 2000
            and len(old_meta) == len(paras)
            and all(
                old_meta.get(n, {}).get("mode") == "whole"
                and old_meta.get(n, {}).get("say") == spoken_list[n - 1]
                and old_meta.get(n, {}).get("speaker") == DOUBAO_SPK
                and old_meta.get(n, {}).get("rate") == args.rate
                and old_meta.get(n, {}).get("ctx") == ctx_val
                and Path(f"tts/{n:02d}.mp3").is_file()
                for n in range(1, len(paras) + 1)
            )
        )
        if cache_ok:
            res = [old_meta[n] for n in range(1, len(paras) + 1)]
            for r in res:
                print(f"{r['n']:02d} [doubao:whole:cached] {r['dur']:5.2f}s | {r['say']}", flush=True)
            print("合计配音净时长:", round(sum(r["dur"] for r in res), 2), "秒，共", len(res), "句（整篇连贯缓存复用）")
            return

        whole_raw = "tts/full_raw.mp3"
        whole_text = "\n".join(spoken_list)
        try:
            print(f"[tts/whole] 豆包 2.0 整篇连贯合成中（speaker={DOUBAO_SPK}, rate={args.rate}）...", flush=True)
            doubao_tts.tts(whole_text, DOUBAO_SPK, whole_raw, rate=args.rate, ctx=ctx_val)
            _trim_silence(whole_raw, full_mp3)
            Path(whole_raw).unlink(missing_ok=True)
            total_dur = dur(full_mp3)

            spans, words_out = _align_whole_with_whisper(full_mp3, spoken_list, total_dur)
            if spans is None:
                spans = _align_whole_with_silence(full_mp3, spoken_list, total_dur)

            res = []
            for n, (raw_text, spoken, (ss_i, to_i)) in enumerate(zip(paras, spoken_list, spans), 1):
                mp3 = f"tts/{n:02d}.mp3"
                _slice_from_full(full_mp3, ss_i, to_i, mp3)
                d_i = round(to_i - ss_i, 3)
                res.append({
                    "n": n,
                    "file": mp3,
                    "dur": d_i,
                    "say": spoken,
                    "text": raw_text,
                    "engine": "doubao",
                    "mode": "whole",
                    "speaker": DOUBAO_SPK,
                    "rate": args.rate,
                    "ctx": ctx_val,
                    "full_file": full_mp3,
                    "full_ss": round(ss_i, 3),
                    "full_to": round(to_i, 3),
                })
                print(f"{n:02d} [doubao:whole] {ss_i:5.2f}s-{to_i:5.2f}s ({d_i:4.2f}s) | {spoken}", flush=True)

            Path("tts/meta.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
            if words_out is not None:
                Path("tts/words.json").write_text(json.dumps(words_out, ensure_ascii=False, indent=1), encoding="utf-8")
                print("[tts/whole] 已同步写入 tts/words.json（words_all.py 将自动复用）", flush=True)
            print("合计配音净时长:", round(total_dur, 2), "秒，共", len(res), "句（整篇连贯模式）")
            return
        except Exception as e:
            Path(whole_raw).unlink(missing_ok=True)
            if args.engine == "doubao":
                raise
            print(f"[tts/whole] 豆包整篇合成失败，自动回退逐段多引擎模式: {e}", flush=True)

    # 逐段模式 / 单句局部重配 / Edge / OneCore 降级
    res = []
    for n, (raw_text, spoken) in enumerate(zip(paras, spoken_list), 1):
        mp3 = f"tts/{n:02d}.mp3"
        prev = old_meta.get(n, {})
        need_regen = args.force or (n in only) or not (Path(mp3).is_file() and Path(mp3).stat().st_size > 1000)
        if not need_regen and prev.get("say") != spoken and not only:
            need_regen = True
        if need_regen:
            mp3, used_eng = synth_one(n, spoken, args.engine, args.rate, ctx_val)
            d = round(dur(mp3), 3)
            entry = {
                "n": n,
                "file": mp3,
                "dur": d,
                "say": spoken,
                "text": raw_text,
                "engine": used_eng,
                "mode": "segment",
            }
            if used_eng == "doubao":
                entry.update({"speaker": DOUBAO_SPK, "rate": args.rate, "ctx": ctx_val})
        else:
            entry = dict(prev)
            entry["n"] = n
            entry["file"] = mp3
            entry["say"] = spoken
            entry["text"] = raw_text
            entry.setdefault("engine", "cached")
            entry.setdefault("mode", "segment")
            if entry.get("mode") != "whole":
                entry["dur"] = round(dur(mp3), 3)
        res.append(entry)
        tag = f"{entry['engine']}:{entry['mode']}" if entry.get("mode") == "whole" else entry["engine"]
        print(f"{n:02d} [{tag}] {entry['dur']:5.2f}s | {spoken}", flush=True)

    Path("tts/meta.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("合计配音净时长:", round(sum(r["dur"] for r in res), 2), "秒，共", len(res), "句")


if __name__ == "__main__":
    main()
