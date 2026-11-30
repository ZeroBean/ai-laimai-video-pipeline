"""合成全片音轨（无 BGM、无音效，支持原声片段响度对齐，双遍 loudnorm 标准化至 -14 LUFS / 48kHz WAV）。
用法: python tools/score.py film/out/audio_v1.wav
"""
import json
import os
import subprocess
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FF, ROOT

os.chdir(ROOT)
SR = 44100


def dec(f: str, ss=None, to=None) -> np.ndarray:
    cmd = [FF, "-v", "quiet"]
    if ss is not None:
        cmd += ["-ss", str(ss), "-to", str(to)]
    cmd += ["-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def main():
    out_wav = sys.argv[1] if len(sys.argv) > 1 else "film/out/audio_v1.wav"
    Path(out_wav).parent.mkdir(parents=True, exist_ok=True)
    TL = json.loads(Path("tts/timeline.json").read_text(encoding="utf-8"))
    TOTAL = TL[-1]["e"] + 1.4
    NF = round(TOTAL * 30)
    T = NF / 30.0

    n = int((T + 0.5) * SR)
    voice = np.zeros(n, np.float32)
    for L in TL:
        if "file" in L:
            a = dec(L["file"])
            s = int(L["base"] * SR)
            end = min(n, s + len(a))
            voice[s:end] += a[: end - s]

    active = voice[np.abs(voice) > 1e-3]
    v_rms = float(np.sqrt(np.mean(active ** 2))) if len(active) else 0.1

    for L in TL:
        if "clip" in L:
            a = dec(L["src"], L["clip"][0], L["clip"][1])
            c_act = a[np.abs(a) > 1e-3]
            c_rms = float(np.sqrt(np.mean(c_act ** 2))) if len(c_act) else 1.0
            a *= v_rms / (c_rms + 1e-9) * 0.9
            fd = min(len(a) // 2, int(0.06 * SR))
            if fd > 0:
                a[:fd] *= np.linspace(0, 1, fd)
                a[-fd:] *= np.linspace(1, 0, fd)
            s = int(L["base"] * SR)
            end = min(n, s + len(a))
            voice[s:end] += a[: end - s]

    mix = np.stack([voice, voice], 1)
    e_idx = min(len(mix), int(T * SR))
    fo = min(e_idx, int(0.45 * SR))
    mix[e_idx:] = 0
    if fo > 0:
        mix[e_idx - fo:e_idx] *= np.linspace(1, 0, fo)[:, None]
    mix = mix[: int(round(NF / 30.0 * SR))]
    peak = float(np.abs(mix).max())
    if peak > 0:
        mix *= 0.95 / max(0.95, peak)

    raw = out_wav + ".raw.wav"
    subprocess.run(
        [FF, "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", raw],
        input=mix.astype(np.float32).tobytes(),
        check=True,
    )
    r = subprocess.run(
        [FF, "-i", raw, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True,
        text=True,
    ).stderr
    j = json.loads(r[r.rindex("{"): r.rindex("}") + 1])
    af = (
        f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
        f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:"
        "linear=true,alimiter=limit=0.85:level=false:attack=2:release=60"
    )
    subprocess.run([FF, "-y", "-v", "error", "-i", raw, "-af", af, "-ar", "48000", out_wav], check=True)
    Path(raw).unlink(missing_ok=True)
    print(f"SCORE_DONE {out_wav} | NF={NF} | input_i={j['input_i']} LUFS -> -14 LUFS")


if __name__ == "__main__":
    main()
