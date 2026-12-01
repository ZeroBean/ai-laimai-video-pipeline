"""按 film/shots.js 预抽视频帧序列（跨平台纯 Python 版，无需 Node.js）：
将实拍视频片段按成片帧率 30fps 预裁切/旋转/虚化为静态帧序列 film/seq/<id>/0001.jpg，并输出 film/seqinfo.js。
模式 m:
  - full : 竖屏满幅裁切（cx=裁切中心 x，按 1920 宽计；ch=裁取上方高度比例，用于躲底部台标/滚动字幕）
  - fill : 横版视频完整居中 + 上下同源高斯模糊填充
  - rot  : 顺时针旋转 90° 后满幅（适合螺旋练习册等横拍物件，避免竖裁放大变糊）
  - blur : 满幅虚化背景
  - img  : 纯 DOM/网页/SVG 镜头，无需抽帧
用法:
  python tools/prep.py              # 仅抽取缺失或帧数不足的镜头
  python tools/prep.py h1 anth      # 强制重抽指定镜头 id
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import CHROME, FF, ROOT

os.chdir(ROOT)


_STR_RE = re.compile(r"""('(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")""")


def _strip_js_line_comment(raw: str) -> str:
    """去掉行尾 // 注释，但保留字符串字面量内部的 //。"""
    parts = _STR_RE.split(raw)
    out = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            out.append(part)
        else:
            pos = part.find("//")
            if pos >= 0:
                out.append(part[:pos])
                break
            out.append(part)
    return "".join(out).strip()


def _transform_js_code_outside_strings(line: str) -> str:
    """仅对字符串字面量之外的 JS 代码做 .8->0.8 与对象键补引号转换，避免破坏 eq 滤镜等字符串内容。"""
    parts = _STR_RE.split(line)
    for idx in range(0, len(parts), 2):
        code = parts[idx]
        code = re.sub(r"(?<![0-9A-Za-z_])\.(\d+)", r"0.\1", code)
        code = re.sub(r"(?<=[{,\s])([A-Za-z_]\w*)\s*:", r'"\1":', code)
        parts[idx] = code
    return "".join(parts)


def _eval_shots_pure_python(tl_path: Path, shots_path: Path) -> list[dict]:
    tl = json.loads(tl_path.read_text(encoding="utf-8"))
    total = round(tl[-1]["e"] + 1.4, 2) if tl else 10.0

    def SN(n):
        for item in tl:
            if item["n"] == n:
                return item
        raise KeyError(f"时间轴不存在句号 {n}")

    S = lambda n: SN(n)["s"]
    E = lambda n: SN(n)["e"]
    T0 = lambda n, k=0: SN(n)["scr"][k]["t"]
    CE = lambda n, k=0: SN(n)["scr"][k]["e"]

    def AT(n, w):
        L = SN(n)
        q = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", str(w))
        i = L["ref"].find(q)
        if i < 0 and L.get("raw"):
            j = L["raw"].find(q)
            if j >= 0:
                i = min(len(L["ct"]) - 1, round(j * len(L["ref"]) / max(1, len(L["raw"]))))
        if i < 0:
            raise KeyError(f"AT 未找到 {n} {w}")
        return L["base"] + L["ct"][i]

    SH: list[dict] = []

    def sh(id_, a, b, o=None):
        item = {"id": id_, "a": float(a), "b": float(b), "rate": 1, "m": "full", "cx": 960}
        if o:
            item.update(o)
        SH.append(item)

    src = shots_path.read_text(encoding="utf-8")
    lines = []
    for raw in src.splitlines():
        line = _strip_js_line_comment(raw)
        if not line:
            continue
        if line.startswith(("function sh(", "(function", "})()", "const SH", "const SHID", "window.SH")):
            continue
        if line.startswith("const "):
            line = line[len("const "):]
            # 拆开同一行多个 const a = 1, b = 2;（跳过字符串内部逗号）
            parts = [p.strip().rstrip(";") for p in re.split(r",(?=(?:[^'\"]|'[^']*'|\"[^\"]*\")*$)", line) if "=" in p]
            lines.extend(_transform_js_code_outside_strings(p) for p in parts)
            continue
        line = _transform_js_code_outside_strings(line.rstrip(";"))
        lines.append(line)

    env = {"SN": SN, "S": S, "E": E, "T0": T0, "CE": CE, "AT": AT, "TOTAL": total, "SH": SH, "sh": sh, "true": True, "false": False, "null": None}
    exec("\n".join(lines), {"__builtins__": {}}, env)
    return SH


def load_shots() -> list[dict]:
    tl_json = ROOT / "tts" / "timeline.json"
    shots_js = ROOT / "film" / "shots.js"
    if not shots_js.is_file():
        return []
    try:
        return _eval_shots_pure_python(tl_json, shots_js)
    except Exception as py_err:
        print(f"[prep] 纯 Python 解析 shots.js 失败 ({py_err})，切换浏览器解析...", flush=True)
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--allow-file-access-from-files"])
            p = b.new_page()
            p.add_script_tag(path=str(ROOT / "film" / "timeline.js"))
            p.add_script_tag(path=str(shots_js))
            res = p.evaluate("() => SH")
            b.close()
            return res


def main():
    only = set(sys.argv[1:])
    F = ROOT / "film"
    (F / "seq").mkdir(parents=True, exist_ok=True)
    shots = load_shots()
    info: dict[str, int] = {}

    for s in shots:
        if s.get("m") == "img":
            continue
        sid = s["id"]
        seq_dir = F / "seq" / sid
        n_frames = math.ceil((s["b"] - s["a"]) * 30) + 2
        have = len(list(seq_dir.glob("*.jpg"))) if seq_dir.is_dir() else 0

        if (sid in only) or (not only and have < n_frames):
            shutil.rmtree(seq_dir, ignore_errors=True)
            seq_dir.mkdir(parents=True, exist_ok=True)
            src_video = (F / s["src"]).resolve()
            if not src_video.is_file():
                raise FileNotFoundError(f"镜头 {sid} 找不到视频素材: {src_video}")

            probe = subprocess.run([FF, "-i", str(src_video)], capture_output=True, text=True).stderr
            m = re.search(r"(\d{3,5})x(\d{3,5})", probe)
            if not m:
                raise RuntimeError(f"无法解析视频分辨率: {src_video}")
            sw, shh = int(m.group(1)), int(m.group(2))
            eq = (s["eq"] + ",") if s.get("eq") else ""
            rate = float(s.get("rate", 1.0))
            mode = s.get("m", "full")

            if mode == "full":
                ch = round(shh * float(s.get("ch", 1.0)) / 2) * 2
                w = round(ch * 1080 / 1920 / 2) * 2
                cx = float(s.get("cx", 960))
                x = max(0, min(sw - w, round(cx * sw / 1920.0 - w / 2.0)))
                pts_part = f",setpts=(PTS-STARTPTS)/{rate}" if abs(rate - 1.0) > 1e-6 else ""
                vf = f"{eq}crop={w}:{ch}:{x}:0,scale=1080:1920:flags=lanczos,unsharp=5:5:0.6{pts_part},fps=30"
            elif mode == "fill":
                vf = f"{eq}fps=30,split[a][b];[a]scale=-2:1920,crop=1080:1920,boxblur=28:2,eq=brightness=-0.04[bg];[b]scale=1080:-2:flags=lanczos[fg];[bg][fg]overlay=0:(H-h)/2"
            elif mode == "rot":
                vf = f"{eq}fps=30,transpose=1,scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,unsharp=5:5:0.5"
            elif mode == "blur":
                vf = f"{eq}fps=30,scale=-2:1920,crop=1080:1920,boxblur=24:2"
            elif mode == "land":
                vf = f"{eq}fps=30,scale=1080:-2:flags=lanczos,unsharp=5:5:0.4"
            else:
                raise ValueError(f"未知抽帧模式: {mode}")

            clip_dur = (s["b"] - s["a"]) * rate + 0.5
            ss_val = float(s.get("ss", 0))
            dm = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", probe)
            if dm:
                vdur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3))
                if ss_val + clip_dur > vdur:
                    usable = max(0.5, vdur - clip_dur - 0.1)
                    ss_val = round(ss_val % usable, 2) if vdur > clip_dur else 0.0
            cmd = [
                FF, "-y", "-v", "error",
                "-ss", str(ss_val),
                "-t", f"{clip_dur:.2f}",
                "-i", str(src_video),
                "-an", "-filter_complex", vf,
                "-frames:v", str(n_frames),
                "-q:v", "2",
                str(seq_dir / "%04d.jpg"),
            ]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(f"抽帧失败 [{sid}]: {r.stderr}")
            cnt = len(list(seq_dir.glob("*.jpg")))
            print(f"seq {sid}: {cnt}/{n_frames} frames")

        info[sid] = len(list(seq_dir.glob("*.jpg")))

    (F / "seqinfo.js").write_text(f"const SEQN = {json.dumps(info)};\nwindow.SEQN = SEQN;\n", encoding="utf-8")
    print(f"PREP_DONE {len(info)} video shots | {sum(info.values())} total frames")


if __name__ == "__main__":
    main()
