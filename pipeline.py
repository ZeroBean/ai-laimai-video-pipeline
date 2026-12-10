"""「AI来龙去脉」跨平台单入口阶段编排器（配合 4 拍板点实现两拍板点之间一键跑通，无需依赖 Bash 或 Node.js）。

统一调用方式：
  python pipeline.py <stage> ...

核心子命令：
  init   <ep> [成片名] [--account AI来龙去脉]      初始化单期目录到工作区内 episodes/<ep>
  tts    <ep> [句号...] [--engine auto] [--force]  整句配音并输出每句精确时间表
  fetch  <ep> [--manifest film/cuts/media_manifest.json]
                                                   按清单批量执行 webhl / shot_page / Mixkit / yt-dlp / 静帧抽取 / 缩略图总览
  kf     <ep> [1 2 ...] [--grid kf/关键帧总览_v1.jpg] [--copy-to ...]
                                                   渲染关键帧并自动拼接总览图
  prep   <ep> [--stills 1.2 5.0 ...] [--skip-words]
                                                   串联 words_all -> gen_timeline -> prep -> 预检 stills + 网格图
  build  <ep> [--workers 2] [--out ...] [--copy-to ...]
                                                   串联 build_v1 -> dull_scan(3.0) -> final_qc -> fsheet(24) -> ffprobe
  patch  <ep> <起1> <止1> [...] [--reprep id...] [--out ...] [--copy-to ...]
                                                   可选重抽指定镜头 -> patch 热补丁 -> dull_scan(3.0) -> fsheet(24) -> ffprobe
  check  [ep]                                      校验工作区环境（smoke_check）或检查指定剧集目录完整性
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

KIT_ROOT = Path(__file__).resolve().parent
REPO_SCRIPTS = KIT_ROOT / "scripts"
PY = sys.executable


def _load_env() -> dict[str, str]:
    candidates = [KIT_ROOT / ".env", Path.home() / ".config" / "ai-laimai" / ".env"]
    if os.environ.get("AI_LAIMAI_ENV"):
        candidates.insert(0, Path(os.environ["AI_LAIMAI_ENV"]))
    data: dict[str, str] = {}
    for env_p in candidates:
        if env_p.is_file():
            for raw in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip("'").strip('"')
                data[k] = v
                if k and k not in os.environ:
                    os.environ[k] = v
    return data


ENV_MAP = _load_env()


def _bin(key: str, fallback_names: list[str], extra_paths: list[str] | None = None) -> str:
    if os.environ.get(key) and Path(os.environ[key]).is_file():
        return os.environ[key]
    for name in fallback_names:
        hit = shutil.which(name)
        if hit:
            return hit
    for p in (extra_paths or []):
        ep = Path(os.path.expandvars(p))
        if ep.is_file():
            return str(ep)
    return fallback_names[0]


FF = _bin("FFMPEG", ["ffmpeg.exe", "ffmpeg"], [r"C:\ffmpeg\bin\ffmpeg.exe", r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"])
FP = _bin("FFPROBE", ["ffprobe.exe", "ffprobe"], [r"C:\ffmpeg\bin\ffprobe.exe", r"C:\Program Files\ffmpeg\bin\ffprobe.exe"])
YTDLP = _bin("YTDLP", ["yt-dlp.exe", "yt-dlp"], [str(Path(PY).parent / "Scripts" / "yt-dlp.exe")])


def _resolve_ep(ep_name: str) -> Path:
    p = Path(ep_name)
    if p.is_dir():
        return p.resolve()
    local_ep = KIT_ROOT / "episodes" / ep_name
    if local_ep.is_dir():
        return local_ep.resolve()
    ex_ep = KIT_ROOT / "examples" / ep_name
    if ex_ep.is_dir():
        return ex_ep.resolve()
    raise SystemExit(f"[ERROR] 找不到剧集目录: {local_ep}")


def _require_py_tool(ep: Path, rel: str) -> Path:
    p = ep / rel
    if not p.is_file():
        raise SystemExit(
            f"[ERROR] {ep.name} 缺少纯 Python 工具 {rel}（该目录可能由旧版 scripts/new_episode.sh 或范例目录生成，"
            f"请直接使用其原生脚本，或通过 `python pipeline.py init` 初始化新期）"
        )
    return p


def _default_mp4(ep: Path, out_arg: str | None = None) -> Path:
    if out_arg:
        name = out_arg if out_arg.endswith(".mp4") else (out_arg + ".mp4")
        p = Path(name)
        return p if p.is_absolute() else (ep / name)
    bv_py = ep / "tools" / "build_v1.py"
    if bv_py.is_file():
        bv = bv_py.read_text(encoding="utf-8")
        m = re.search(r'DEFAULT_OUT\s*=\s*"([^"]+)"', bv)
        if m:
            return ep / m.group(1)
    bv_sh = ep / "tools" / "build_v1.sh"
    if bv_sh.is_file():
        sh_txt = bv_sh.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r'-shortest\s+"([^"]+\.mp4)"', sh_txt)
        if m:
            return ep / m.group(1)
    return ep / f"{ep.name}_v1.mp4"


def _run(cmd: list[str], cwd: Path | None = None, step_title: str = "") -> None:
    if step_title:
        print(f"\n=== {step_title} ===", flush=True)
    r = subprocess.run(cmd, cwd=str(cwd) if cwd else None)
    if r.returncode != 0:
        raise SystemExit(r.returncode)


def _ffprobe_summary(mp4: Path) -> None:
    print("\n=== ffprobe 校验 ===", flush=True)
    subprocess.run(
        [
            FP, "-v", "error",
            "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,sample_rate",
            "-of", "compact",
            str(mp4),
        ],
        check=True,
    )


def _copy_if_requested(src: Path, copy_to: str | None) -> None:
    if not copy_to or not src.is_file():
        return
    dst = Path(copy_to)
    if dst.is_dir() or str(copy_to).endswith(("/", "\\")):
        dst.mkdir(parents=True, exist_ok=True)
        dst = dst / src.name
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    print(f"COPIED -> {dst}", flush=True)


def cmd_init(args: argparse.Namespace) -> None:
    cmd = [PY, str(REPO_SCRIPTS / "new_episode.py"), args.ep]
    if args.outname:
        cmd.append(args.outname)
    cmd += ["--root", str(KIT_ROOT), "--account", args.account, "--style", args.style]
    _run(cmd, cwd=KIT_ROOT, step_title=f"初始化工作区内剧集 episodes/{args.ep} ({args.style})")


def cmd_flow(args: argparse.Namespace) -> None:
    ep = _resolve_ep(args.ep)
    script = "tools/gen_frames_gemini.py" if args.target == "frames" else "tools/gen_flow_video.py"
    tool_py = _require_py_tool(ep, script)
    mode = args.mode or "export"
    cmd = [PY, str(tool_py), "--manifest", args.manifest, "--mode", mode]
    if args.only:
        cmd += ["--only", *args.only]
    if args.force:
        cmd.append("--force")
    if args.dry_run:
        cmd.append("--dry-run")
    if args.gflow_model:
        cmd += ["--gflow-model", args.gflow_model]
    if args.gflow_project:
        cmd += ["--gflow-project", args.gflow_project]
    if args.browser_visibility:
        cmd += ["--browser-visibility", args.browser_visibility]
    if args.target == "frames":
        if args.safezone:
            cmd.append("--safezone")
    else:
        if args.max_credits is not None:
            cmd += ["--max-credits", str(args.max_credits)]
        if args.duration is not None:
            cmd += ["--duration", str(args.duration)]
        if args.resolution:
            cmd += ["--resolution", args.resolution]
        if args.write_shots_snippet:
            cmd.append("--write-shots-snippet")
    _run(cmd, cwd=ep, step_title=f"Gemini/gflow {args.target} ({mode} -> {ep.name})")


def cmd_tts(args: argparse.Namespace) -> None:
    ep = _resolve_ep(args.ep)
    cmd = [PY, str(ep / "tools" / "tts.py"), "--engine", args.engine, "--mode", args.mode]
    if args.script:
        cmd += ["--script", args.script]
    if args.rate is not None:
        cmd += ["--rate", str(args.rate)]
    if args.ctx is not None:
        cmd += ["--ctx", args.ctx]
    if args.force:
        cmd.append("--force")
    cmd += [str(i) for i in args.indices]
    _run(cmd, cwd=ep, step_title=f"豆包/自适应配音 ({ep.name})")

    meta_p = ep / "tts" / "meta.json"
    if meta_p.is_file():
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        t = 0.20
        prev_m = None
        print("\n--- 估算逐句时间戳（供分镜参考） ---", flush=True)
        for idx, m in enumerate(meta):
            if idx > 0:
                contiguous_whole = (
                    prev_m is not None
                    and prev_m.get("mode") == "whole"
                    and m.get("mode") == "whole"
                    and prev_m.get("full_file") == m.get("full_file")
                )
                if not contiguous_whole:
                    t += 0.25
            s0, e0 = t, t + m["dur"]
            print(f"  S{m['n']:02d} [{s0:5.1f}s - {e0:5.1f}s] ({m['dur']:4.2f}s) | {m['text']}", flush=True)
            t = e0
            prev_m = m
        print(f"  预计成片总时长: ~{t + 1.4:.1f}s", flush=True)


def cmd_fetch(args: argparse.Namespace) -> None:
    ep = _resolve_ep(args.ep)
    mf_path = ep / args.manifest
    if not mf_path.is_file():
        raise SystemExit(f"[ERROR] 未找到素材采集清单: {mf_path}")
    mf = json.loads(mf_path.read_text(encoding="utf-8"))
    hdr = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"}

    # 1. Mixkit 1080p/720p B-roll
    for item in mf.get("mixkit", []):
        vid = item["id"]
        dst = ep / item["out"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_file() and dst.stat().st_size > 100_000 and not args.force:
            print(f"[mixkit cached] {dst.name}", flush=True)
            continue
        ok = False
        for q in ("1080", "720"):
            url = f"https://assets.mixkit.co/videos/{vid}/{vid}-{q}.mp4"
            try:
                data = urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=40).read()
                if len(data) > 50_000:
                    dst.write_bytes(data)
                    print(f"[mixkit ok] {dst.name} ({q}p, {len(data) // 1024} KB)", flush=True)
                    ok = True
                    break
            except Exception:
                pass
        if not ok:
            print(f"[mixkit WARN] 下载失败 id={vid}", flush=True)

    # 2. yt-dlp clean video downloads (<=1080p)
    # 注：按踩坑记录，避免使用 yt-dlp --download-sections（易致 ffmpeg 崩溃），改整条下载后用 ffmpeg 裁切
    for item in mf.get("ytdlp", []):
        dst = ep / item["out"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_file() and dst.stat().st_size > 200_000 and not args.force:
            print(f"[ytdlp cached] {dst.name}", flush=True)
            continue
        max_h = int(item.get("max_height", 1080))
        fmt = f"bestvideo[height<={max_h}][ext=mp4]/best[height<={max_h}][ext=mp4]/bestvideo[height<={max_h}]"
        sec_start, sec_end = item.get("start"), item.get("end")
        if item.get("sections") and (sec_start is None and sec_end is None):
            m_sec = re.match(r"^\*?([0-9:.]+)-([0-9:.]+)$", str(item["sections"]).strip())
            if m_sec:
                sec_start, sec_end = m_sec.group(1), m_sec.group(2)
        if sec_start is not None or sec_end is not None:
            raw_tmp = dst.with_name(dst.stem + ".full" + dst.suffix)
            cmd = [YTDLP, "-f", fmt, "--no-playlist", "-o", str(raw_tmp), item["url"]]
            _run(cmd, cwd=ep, step_title=f"yt-dlp 整条下载 {dst.name}")
            trim_cmd = [FF, "-y", "-v", "error"]
            if sec_start is not None:
                trim_cmd += ["-ss", str(sec_start)]
            if sec_end is not None:
                trim_cmd += ["-to", str(sec_end)]
            trim_cmd += ["-i", str(raw_tmp), "-c", "copy", str(dst)]
            _run(trim_cmd, cwd=ep, step_title=f"ffmpeg 裁切片段 {dst.name}")
            raw_tmp.unlink(missing_ok=True)
        else:
            cmd = [YTDLP, "-f", fmt, "--no-playlist", "-o", str(dst), item["url"]]
            _run(cmd, cwd=ep, step_title=f"yt-dlp 下载 {dst.name}")

    # 3. webhl.py in-place Chinese webpage highlights
    for item in mf.get("webhl", []):
        webhl_py = _require_py_tool(ep, "tools/webhl.py")
        cmd = [PY, str(webhl_py), item["url"], str(ep / item["cuts"]), str(item.get("width", 760))]
        if item.get("nojs"):
            cmd.append("--nojs")
        if item.get("hidefixed", True):
            cmd.append("--hidefixed")
        _run(cmd, cwd=ep, step_title=f"webhl 原件高亮 {item['cuts']}")

    # 4. shot_page.py hero shots
    for item in mf.get("shot_page", []):
        shot_py = _require_py_tool(ep, "tools/shot_page.py")
        cmd = [PY, str(shot_py), item["url"], str(ep / item["out"]), str(item.get("w", 1280)), str(item.get("h", 1500))]
        _run(cmd, cwd=ep, step_title=f"shot_page 截屏 {item['out']}")

    # 5. Still frame extractions for kf.js
    for item in mf.get("stills", []):
        src = ep / item["src"]
        dst = ep / item["out"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        _run([FF, "-y", "-v", "error", "-ss", str(item["ss"]), "-i", str(src), "-frames:v", "1", "-q:v", "2", str(dst)], cwd=ep)
        print(f"[still ok] {dst.name}", flush=True)

    # 6. Video contact sheets for visual QA
    for item in mf.get("fsheets", []):
        src = ep / item["src"]
        dst = ep / item["out"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        cmd = [PY, str(ep / "tools" / "fsheet.py"), str(src), str(item.get("n", 12)), str(dst)]
        if item.get("a") is not None and item.get("b") is not None:
            cmd += [str(item["a"]), str(item["b"])]
        _run(cmd, cwd=ep, step_title=f"缩略图总览 {dst.name}")

    print("\nFETCH_STAGE_DONE", flush=True)


def cmd_kf(args: argparse.Namespace) -> None:
    ep = _resolve_ep(args.ep)
    render_py = _require_py_tool(ep, "tools/render.py")
    nums = args.nums
    if not nums:
        kf_src = (ep / "film" / "kf.js").read_text(encoding="utf-8")
        found = sorted(set(int(m) for m in re.findall(r"n\s*===\s*(\d+)", kf_src)))
        nums = found or [1, 2, 3, 4, 5, 6]
    _run([PY, str(render_py), "kf", *[str(n) for n in nums]], cwd=ep, step_title=f"渲染关键帧 {nums}")

    kf_files = [str(ep / "kf" / f"kf{n:02d}.jpg") for n in nums]
    grid_out = ep / args.grid
    _run([PY, str(ep / "tools" / "grid.py"), str(grid_out), *kf_files], cwd=ep, step_title=f"拼接关键帧总览 {grid_out.name}")
    _copy_if_requested(grid_out, args.copy_to)


def cmd_prep(args: argparse.Namespace) -> None:
    ep = _resolve_ep(args.ep)
    prep_py = _require_py_tool(ep, "tools/prep.py")
    if not args.skip_words:
        _run([PY, str(ep / "tools" / "words_all.py")], cwd=ep, step_title="Whisper 逐字对齐")
    _run([PY, str(ep / "tools" / "gen_timeline.py")], cwd=ep, step_title="生成语义时间轴 timeline.js")
    _run([PY, str(prep_py)], cwd=ep, step_title="预抽 30fps 实拍视频序列")
    if args.stills:
        render_py = _require_py_tool(ep, "tools/render.py")
        for old in (ep / "film" / "out").glob("still_*.jpg"):
            old.unlink(missing_ok=True)
        _run([PY, str(render_py), "stills", *[str(s) for s in args.stills]], cwd=ep, step_title="渲染全片预检 stills")
        stills_sorted = [str(ep / "film" / "out" / f"still_{float(s):.2f}.jpg") for s in args.stills]
        grid_out = ep / "kf" / "scenes_check_v1.jpg"
        _run([PY, str(ep / "tools" / "grid.py"), str(grid_out), *stills_sorted], cwd=ep, step_title="拼接预检帧总览")
    print("\nPREP_STAGE_DONE", flush=True)


def cmd_build(args: argparse.Namespace) -> None:
    ep = _resolve_ep(args.ep)
    build_py = _require_py_tool(ep, "tools/build_v1.py")
    mp4 = _default_mp4(ep, args.out)
    bcmd = [PY, str(build_py), "--workers", str(args.workers)]
    if args.out:
        bcmd.insert(2, args.out)
    _run(bcmd, cwd=ep, step_title=f"全片 {args.workers} 进程流式渲染 + -14 LUFS 混音")
    _run([PY, str(ep / "tools" / "dull_scan.py"), str(mp4), str(args.dull_th)], cwd=ep, step_title="去字幕遮罩闷点扫描")
    if not args.skip_asr:
        _run([PY, str(ep / "tools" / "final_qc.py"), str(mp4)], cwd=ep, step_title="成片音轨二次 ASR 复核")
    sheet = ep / "kf" / "成片v1_抽帧总览.jpg"
    _run([PY, str(ep / "tools" / "fsheet.py"), str(mp4), "24", str(sheet)], cwd=ep, step_title="全片 24 帧肉眼巡检总览")
    _ffprobe_summary(mp4)
    _copy_if_requested(sheet, args.copy_to)
    print(f"\nBUILD_STAGE_DONE {mp4}", flush=True)


def cmd_patch(args: argparse.Namespace) -> None:
    ep = _resolve_ep(args.ep)
    patch_py = _require_py_tool(ep, "tools/patch.py")
    mp4 = _default_mp4(ep, args.out)
    if args.reprep:
        prep_py = _require_py_tool(ep, "tools/prep.py")
        _run([PY, str(prep_py), *args.reprep], cwd=ep, step_title=f"重抽指定镜头序列 {args.reprep}")
    pcmd = [PY, str(patch_py), *[str(x) for x in args.ranges]]
    if args.out:
        pcmd += ["--out", args.out]
    _run(pcmd, cwd=ep, step_title=f"秒级局部热补丁 {args.ranges}")
    _run([PY, str(ep / "tools" / "dull_scan.py"), str(mp4), str(args.dull_th)], cwd=ep, step_title="补丁后闷点复扫")
    sheet = ep / "kf" / "成片v1_抽帧总览.jpg"
    _run([PY, str(ep / "tools" / "fsheet.py"), str(mp4), "24", str(sheet)], cwd=ep, step_title="补丁后 24 帧抽帧总览")
    _ffprobe_summary(mp4)
    _copy_if_requested(sheet, args.copy_to)
    print(f"\nPATCH_STAGE_DONE {mp4}", flush=True)


def _latest_script(ep: Path) -> Path | None:
    dated = []
    for f in ep.iterdir():
        if f.is_file():
            m = re.match(r"^(\d{6})文案[Vv](\d+)\.md$", f.name)
            if m:
                dated.append((int(m.group(1)), int(m.group(2)), f))
    if dated:
        dated.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return dated[0][2]
    legacy = ep / "文案_定稿.md"
    return legacy if legacy.is_file() else None


def cmd_check(args: argparse.Namespace) -> None:
    if not args.ep:
        _run([PY, str(KIT_ROOT / "smoke_check.py")], cwd=KIT_ROOT, step_title="运行工作区冒烟自检")
        return
    ep = _resolve_ep(args.ep)
    print(f"Episode: {ep}", flush=True)
    sc = _latest_script(ep)
    print(f"  [{'OK' if sc else '--'}] 正文文案 ({sc.name if sc else '缺失 <YYMMDD>文案V1.md'})", flush=True)
    for rel in ("事实核对.md", "分镜_v1.md", "tts/meta.json", "film/timeline.js", "film/shots.js", "film/scenes.js"):
        p = ep / rel
        print(f"  [{'OK' if p.is_file() else '--'}] {rel}", flush=True)
    mp4 = _default_mp4(ep)
    print(f"  [{'OK' if mp4.is_file() else '--'}] {mp4.name} ({mp4.stat().st_size // 1024 // 1024 if mp4.is_file() else 0} MB)", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="「AI来龙去脉」跨平台单入口阶段编排器")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="在工作区内 episodes/<ep> 初始化新剧集")
    p_init.add_argument("ep")
    p_init.add_argument("outname", nargs="?", default="")
    p_init.add_argument("--account", default="AI来龙去脉")
    p_init.add_argument("--style", choices=["standard", "gemini-flow"], default="standard")
    p_init.set_defaults(func=cmd_init)

    p_tts = sub.add_parser("tts", help="合成配音并打印每句时长估算（默认豆包 2.0 整篇连贯聊天口吻）")
    p_tts.add_argument("ep")
    p_tts.add_argument("indices", nargs="*", type=int)
    p_tts.add_argument("--script", default=None, help="指定正文文件（默认自动读取最新 <YYMMDD>文案V<N>.md）")
    p_tts.add_argument("--engine", choices=["auto", "doubao", "edge", "onecore"], default="auto")
    p_tts.add_argument("--mode", choices=["whole", "segment"], default="whole", help="whole=整篇连贯（默认）；segment=逐段独立")
    p_tts.add_argument("--rate", type=int, default=None, help="覆盖豆包语速（默认 12）")
    p_tts.add_argument("--ctx", default=None, help="覆盖豆包 2.0 语气指令 context_texts")
    p_tts.add_argument("--force", action="store_true")
    p_tts.set_defaults(func=cmd_tts)

    p_fetch = sub.add_parser("fetch", help="按清单批量采集网页原件高亮与实拍素材")
    p_fetch.add_argument("ep")
    p_fetch.add_argument("--manifest", default="film/cuts/media_manifest.json")
    p_fetch.add_argument("--force", action="store_true")
    p_fetch.set_defaults(func=cmd_fetch)

    p_kf = sub.add_parser("kf", help="渲染关键帧并拼接总览图")
    p_kf.add_argument("ep")
    p_kf.add_argument("nums", nargs="*", type=int)
    p_kf.add_argument("--grid", default="kf/关键帧总览_v1.jpg")
    p_kf.add_argument("--copy-to", default=None)
    p_kf.set_defaults(func=cmd_kf)

    p_prep = sub.add_parser("prep", help="对齐 + 时间轴 + 预抽帧 + 可选场景预检帧")
    p_prep.add_argument("ep")
    p_prep.add_argument("--stills", nargs="*", type=float)
    p_prep.add_argument("--skip-words", action="store_true")
    p_prep.set_defaults(func=cmd_prep)

    p_build = sub.add_parser("build", help="全片并行渲染 + 闷点扫描 + 二次ASR + 24帧总览")
    p_build.add_argument("ep")
    p_build.add_argument("--workers", type=int, default=2)
    p_build.add_argument("--out", default=None)
    p_build.add_argument("--dull-th", type=float, default=3.0)
    p_build.add_argument("--skip-asr", action="store_true")
    p_build.add_argument("--copy-to", default=None)
    p_build.set_defaults(func=cmd_build)

    p_patch = sub.add_parser("patch", help="秒级局部热补丁 + 复扫 + 24帧总览")
    p_patch.add_argument("ep")
    p_patch.add_argument("ranges", nargs="+", type=float)
    p_patch.add_argument("--reprep", nargs="*", default=[])
    p_patch.add_argument("--out", default=None)
    p_patch.add_argument("--dull-th", type=float, default=3.0)
    p_patch.add_argument("--copy-to", default=None)
    p_patch.set_defaults(func=cmd_patch)

    p_chk = sub.add_parser("check", help="环境冒烟自检或剧集状态检查")
    p_chk.add_argument("ep", nargs="?", default="")
    p_chk.set_defaults(func=cmd_check)

    p_flow = sub.add_parser("flow", help="Gemini 首尾帧生图 & gflow-cli/Flow 首尾帧生视频调度")
    p_flow.add_argument("ep")
    p_flow.add_argument("target", choices=["frames", "videos"])
    p_flow.add_argument("--manifest", default="film/flow_manifest.json")
    p_flow.add_argument("--mode", choices=["gflow", "export", "api", "check", "ingest"], default="export")
    p_flow.add_argument("--only", nargs="*", default=[])
    p_flow.add_argument("--force", action="store_true")
    p_flow.add_argument("--dry-run", action="store_true")
    p_flow.add_argument("--gflow-model", default="")
    p_flow.add_argument("--gflow-project", default="")
    p_flow.add_argument("--max-credits", type=int, default=None)
    p_flow.add_argument("--browser-visibility", choices=["headed", "auto", "headless"], default="")
    p_flow.add_argument("--safezone", action="store_true")
    p_flow.add_argument("--duration", type=int, choices=[4, 6, 8], default=None)
    p_flow.add_argument("--resolution", choices=["720p", "1080p"], default="")
    p_flow.add_argument("--write-shots-snippet", action="store_true")
    p_flow.set_defaults(func=cmd_flow)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
