"""整句配音合成（跨平台多引擎自适应版）：
自动读取最新版 <YYMMDD>文案V<N>.md（支持含 `## 口播正文` 的完整文案，向下兼容 文案_定稿.md），空行分段，一段=一句配音，
自动去除中文与数字/英文间的多余空格（防多读字），应用 SAY 读音映射表，
支持引擎优先级（--engine auto|doubao|edge|onecore）：
  1. doubao : 配置了 DOUBAO_SPEECH_KEY 时使用豆包 2.0（默认 zh_male_liufei_uranus_bigtts，语速 +20）
  2. edge   : 联网可用时使用微软神经网络语音（默认 zh-CN-YunxiNeural，语速 +18%），同时保存原生词级边界供离线对齐兜底
  3. onecore: 完全离线/沙盒环境下自动回退 Windows OneCore 本地语音合成
合成后统一使用 FFmpeg 正反双向 silenceremove 切除首尾静音，输出 tts/NN.mp3 与 tts/meta.json。
用法:
  python tools/tts.py                       # 自动读取最新 <YYMMDD>文案V<N>.md 并合成缺失句子
  python tools/tts.py 3 16                  # 仅重配第 3、16 句
  python tools/tts.py --script 261130文案V2.md
  python tools/tts.py --engine onecore      # 指定配音引擎并重配缺失句
  python tools/tts.py --force               # 全部强制重配
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FF, FP, ROOT
import doubao_tts

os.chdir(ROOT)

DOUBAO_SPK = os.environ.get("DOUBAO_SPEAKER", "zh_male_liufei_uranus_bigtts")
EDGE_SPK = os.environ.get("EDGE_SPEAKER", "zh-CN-YunxiNeural")
EDGE_RATE = os.environ.get("EDGE_RATE", "+18%")
ONECORE_SPK = os.environ.get("ONECORE_SPEAKER", "Yaoyao")
ONECORE_RATE = os.environ.get("ONECORE_RATE", "+15%")

# 专有名词、型号、月份读法替换表（与 gen_timeline.py 保持一致）
SAY = (('Qwen3.8-Max', 'Qwen三点八 Max'), ('Qwen4-Max', 'Qwen四 Max'), ('M3.1 Flash', 'M三点一 Flash'), ('K3.1 Pro', 'K三点一 Pro'), ('H200', 'H二百'), ('6 月', '六月'), ('8 月', '八月'), ('10 月', '十月'), ('11 月', '十一月'), ('7 月', '七月'))


def say(s: str) -> str:
    for a, b in SAY:
        s = s.replace(a, b)
    return re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff0-9A-Za-z])|(?<=[0-9A-Za-z])\s+(?=[\u4e00-\u9fff])", "", s)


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
    # 先切开头静音以测算头部偏移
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


def synth_one(n: int, text: str, engine: str) -> tuple[str, str]:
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
                doubao_tts.tts(text, DOUBAO_SPK, raw, rate=20)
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
    ap.add_argument("indices", nargs="*", type=int, help="仅重配指定句号（从 1 开始）")
    ap.add_argument("--script", default=None, help="指定正文文件路径（默认自动读取最新 <YYMMDD>文案V<N>.md，向下兼容 文案_定稿.md）")
    ap.add_argument("--engine", choices=["auto", "doubao", "edge", "onecore"], default=os.environ.get("TTS_ENGINE", "auto"))
    ap.add_argument("--force", action="store_true", help="强制全部重新合成")
    args = ap.parse_args()

    Path("tts").mkdir(exist_ok=True)
    doc = _find_script(args.script)
    print(f"[tts] 读取正文: {doc.name}", flush=True)
    paras = _extract_body(doc.read_text(encoding="utf-8"))

    if not paras:
        raise SystemExit(f"{doc.name} 中没有有效口播段落。")

    only = set(args.indices)
    old_meta = {}
    if Path("tts/meta.json").is_file():
        try:
            old_meta = {x["n"]: x for x in json.loads(Path("tts/meta.json").read_text(encoding="utf-8"))}
        except Exception:
            pass

    res = []
    for n, raw_text in enumerate(paras, 1):
        mp3 = f"tts/{n:02d}.mp3"
        spoken = say(raw_text)
        need_regen = args.force or (n in only) or not (Path(mp3).is_file() and Path(mp3).stat().st_size > 1000)
        if not need_regen and old_meta.get(n, {}).get("say") != spoken and not only:
            need_regen = True
        used_eng = old_meta.get(n, {}).get("engine", "cached")
        if need_regen:
            mp3, used_eng = synth_one(n, spoken, args.engine)
        d = dur(mp3)
        res.append({"n": n, "file": mp3, "dur": round(d, 3), "say": spoken, "text": raw_text, "engine": used_eng})
        print(f"{n:02d} [{used_eng}] {d:5.2f}s | {spoken}", flush=True)

    Path("tts/meta.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("合计配音净时长:", round(sum(r["dur"] for r in res), 2), "秒，共", len(res), "句")


if __name__ == "__main__":
    main()
