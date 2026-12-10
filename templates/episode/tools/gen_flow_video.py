"""Google Flow 首尾帧生视频工具（三模式：gflow-cli 驱动 Veo 3.1 Lite / export 手册与脚本 / api 官方 SDK + 入库质检）。

用法:
  python tools/gen_flow_video.py --mode gflow [--dry-run] [--max-credits 30] [--only s01_hook]
  python tools/gen_flow_video.py --mode export
  python tools/gen_flow_video.py --mode ingest [--write-shots-snippet]
  python tools/gen_flow_video.py --mode api [--duration 6] [--resolution 720p]
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FF, FP, ROOT
from gen_frames_gemini import _load_font
from grid import _save_under_limit

os.chdir(ROOT)


def _load_manifest(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"未找到首尾帧清单: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _compose_flow_prompt(shot: dict) -> str:
    raw = (shot.get("flow_prompt") or "").strip()
    guard = "Consistent texture and lighting from start frame to end frame, smooth natural physical motion, zero text, zero artifacts."
    return f"{raw} {guard}".strip()


def _build_gflow_video_cmd(
    gflow_bin: str,
    shot: dict,
    start_rel: str,
    end_rel: str,
    out_rel: str,
    model: str,
    vis: str,
    project: str,
    duration: int | None,
    max_credits: int | None,
) -> list[str]:
    cmd = [
        gflow_bin, "video", "i2v",
        "--initial-frame", start_rel,
        "--end-frame", end_rel,
        _compose_flow_prompt(shot),
        "--model", model,
        "--aspect", "9:16",
        "--browser-visibility", vis,
    ]
    dur = duration if duration is not None else shot.get("gen_sec")
    if dur is not None:
        cmd += ["--duration", str(int(dur))]
    if max_credits is not None:
        cmd += ["--max-credits", str(int(max_credits))]
    if project:
        cmd += ["--project", project]
    cmd += ["--out-file", out_rel]
    return cmd


def _shell_cmd(cmd: list[str]) -> str:
    return " ".join(shlex.quote(c) for c in cmd)


def mode_export(
    mf: dict,
    only: set[str],
    gflow_model: str,
    gflow_project: str,
    vis: str,
    duration: int | None,
    max_credits: int | None,
) -> None:
    out_md = ROOT / "资料" / "Flow首尾帧运镜手册.md"
    out_sh = ROOT / "资料" / "run_gflow_videos.sh"
    out_md.parent.mkdir(parents=True, exist_ok=True)
    (ROOT / "素材" / "视频").mkdir(parents=True, exist_ok=True)

    lines = [
        "# Google Flow 首尾帧生视频操作手册（gflow-cli + 网页双用版）",
        "",
        "1. **推荐（本机已安装并登录 `gflow-cli`）**：先跑 `python tools/gen_flow_video.py --mode gflow --dry-run` 检查积分与参数，再正式执行（或跑 `bash 资料/run_gflow_videos.sh`）；",
        "   - 注意：`gflow-cli` 带 `--end-frame` 的首尾帧任务目前**需使用可见浏览器（`--browser-visibility headed`）**；Flow 视频模型优先选用 **`veo-lite`** 或 **`omni-1.2`**（`veo-fast`/`veo-quality`/`omni-flash` 已停用）；",
        "2. **手动网页版**：打开 Google Flow（`https://labs.google/fx/tools/flow`）新建 `9:16` 项目并选 **Frames to Video**，按表上传首尾帧并粘贴运镜词；",
        "3. 下载保存至 `素材/视频/<id>.mp4`，最后跑：`python tools/gen_flow_video.py --mode ingest --write-shots-snippet`（`prep.py` 会自动 `-an` 去除 AI 音轨）。",
        "",
        "| # | 镜头 ID | 目标时长 | 首帧（Start） | 尾帧（End） | 输出视频位置 |",
        "|---|---|---|---|---|---|",
    ]

    sh_lines = [
        "#!/usr/bin/env bash",
        "# 由 tools/gen_flow_video.py --mode export 自动生成：使用 gflow-cli 逐镜生成 9:16 首尾帧视频",
        "# 说明：计费操作不自动重试；若单镜报错请先用 `gflow credits user` 确认是否扣费再单独重跑 `--only <id>`",
        "set -e",
        'cd "$(dirname "$0")/.."',
        "mkdir -p 素材/视频",
        "",
    ]

    shots = [s for s in mf.get("shots", []) if not only or s["id"] in only]
    for idx, shot in enumerate(shots, 1):
        sid = shot["id"]
        lines.append(
            f"| {idx} | `{sid}` | `{shot.get('target_sec', 5.0)}s` | `素材/首尾帧/{sid}_start.png` | `素材/首尾帧/{sid}_end.png` | `素材/视频/{sid}.mp4` |"
        )
    lines += ["", "---", ""]

    for idx, shot in enumerate(shots, 1):
        sid = shot["id"]
        start_rel = f"素材/首尾帧/{sid}_start.png"
        end_rel = f"素材/首尾帧/{sid}_end.png"
        out_rel = f"素材/视频/{sid}.mp4"
        cmd_str = _shell_cmd(
            _build_gflow_video_cmd("gflow", shot, start_rel, end_rel, out_rel, gflow_model, vis, gflow_project, duration, max_credits)
        )
        lines += [
            f"## {idx}. `{sid}` · {shot.get('title', sid)}",
            f"- **Start Frame**：`{start_rel}`",
            f"- **End Frame**：`{end_rel}`",
            f"- **保存位置**：`{out_rel}`（成片目标 `{shot.get('target_sec', 5.0)}s`）",
            "",
            "```text",
            _compose_flow_prompt(shot),
            "```",
            "",
            "```bash",
            cmd_str,
            "```",
            "",
        ]
        sh_lines += [
            f'if [ ! -f {shlex.quote(out_rel)} ]; then',
            f"  {cmd_str}",
            "fi",
            "",
        ]

    sh_lines.append("python tools/gen_flow_video.py --mode ingest --write-shots-snippet")
    out_md.write_text("\n".join(lines), encoding="utf-8")
    out_sh.write_text("\n".join(sh_lines) + "\n", encoding="utf-8")
    try:
        out_sh.chmod(0o755)
    except Exception:
        pass
    print(f"EXPORT_FLOW_DONE -> {out_md} & {out_sh}")


def mode_gflow(
    mf: dict,
    only: set[str],
    force: bool,
    model: str,
    project: str,
    vis: str,
    duration: int | None,
    max_credits: int | None,
    dry_run: bool,
    write_snippet: bool,
) -> None:
    gflow_bin = os.environ.get("GFLOW_BIN") or shutil.which("gflow")
    if not gflow_bin:
        if dry_run:
            gflow_bin = "gflow"
        else:
            raise SystemExit(
                "未在本机找到 `gflow` 命令（ffroliva/gflow-cli）。\n"
                "请先安装并完成一次登录：\n"
                "  uv tool install gflow-cli\n"
                "  uv tool run --from gflow-cli playwright install chromium\n"
                "  gflow auth login --browser chrome\n"
                "若只看调用计划，可先加 `--dry-run` 预演；或使用 `--mode export` / `--mode api`。"
            )

    if vis != "headed":
        print("[提示] gflow-cli 文档指出带 `--end-frame` 的视频在无头模式下可能被拒，建议保持 `--browser-visibility headed`。", flush=True)

    for shot in mf.get("shots", []):
        sid = shot["id"]
        if only and sid not in only:
            continue
        start_rel = f"素材/首尾帧/{sid}_start.png"
        end_rel = f"素材/首尾帧/{sid}_end.png"
        out_rel = f"素材/视频/{sid}.mp4"
        start_p, end_p, out_mp4 = ROOT / start_rel, ROOT / end_rel, ROOT / out_rel

        if out_mp4.is_file() and not force:
            print(f"[cached] {out_mp4}", flush=True)
            continue

        cmd = _build_gflow_video_cmd(gflow_bin, shot, start_rel, end_rel, out_rel, model, vis, project, duration, max_credits)
        if dry_run:
            print(f"[DRY-RUN {sid}] {_shell_cmd(cmd)}", flush=True)
            continue

        if not start_p.is_file() or not end_p.is_file():
            raise SystemExit(f"镜头 {sid} 缺少首尾帧文件: start={start_p.is_file()}, end={end_p.is_file()}")

        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        print(f"[gflow video i2v] [{sid}] model={model} vis={vis} -> {out_rel}", flush=True)
        r = subprocess.run(cmd, cwd=str(ROOT))
        if r.returncode != 0:
            # 计费操作绝不自动重试，防止 Flow 积分重复扣费
            raise SystemExit(
                f"gflow 生成镜头 [{sid}] 失败（退出码 {r.returncode}）。已立即中止，绝不自动重试；"
                f"请先运行 `gflow credits user` 核对积分变动后再决定是否单独重跑 `--only {sid}`。"
            )

    if not dry_run:
        mode_ingest(mf, only, write_snippet=write_snippet)
    else:
        print("GFLOW_VIDEOS_DRY_RUN_OK")


def mode_api(mf: dict, only: set[str], force: bool, model: str, duration: int | None, resolution: str, write_snippet: bool) -> None:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise SystemExit(
            "未配置 GEMINI_API_KEY（或 GOOGLE_API_KEY）。\n"
            "• 若使用 Google Flow 账号积分：请改用 `--mode gflow` 或 `--mode export`；\n"
            "• 若调用 Veo 3.1 API：请在 `.env` 配置 `GEMINI_API_KEY=...`。"
        )
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise SystemExit(f"缺少 Python 依赖 google-genai ({exc})，请先安装或使用 `--mode gflow` / `--mode export`。")

    client = genai.Client(api_key=api_key)
    for shot in mf.get("shots", []):
        sid = shot["id"]
        if only and sid not in only:
            continue
        start_p = ROOT / "素材" / "首尾帧" / f"{sid}_start.png"
        end_p = ROOT / "素材" / "首尾帧" / f"{sid}_end.png"
        out_mp4 = ROOT / "素材" / "视频" / f"{sid}.mp4"
        out_mp4.parent.mkdir(parents=True, exist_ok=True)

        if out_mp4.is_file() and not force:
            print(f"[cached] {out_mp4}", flush=True)
            continue
        if not start_p.is_file() or not end_p.is_file():
            raise SystemExit(f"镜头 {sid} 缺少首尾帧文件: start={start_p.is_file()}, end={end_p.is_file()}")

        first_img = types.Image.from_file(location=str(start_p))
        last_img = types.Image.from_file(location=str(end_p))
        dur = int(duration if duration is not None else (shot.get("gen_sec") or 6))
        if dur not in (4, 6, 8):
            dur = 6 if dur < 7 else 8

        print(f"提交 Veo 首尾帧生视频 [{sid}] ({model}, {dur}s, {resolution}, 9:16)...", flush=True)
        op = client.models.generate_videos(
            model=model,
            prompt=_compose_flow_prompt(shot),
            image=first_img,
            config=types.GenerateVideosConfig(
                aspect_ratio="9:16",
                last_frame=last_img,
                duration_seconds=dur,
                resolution=resolution,
            ),
        )
        t0 = time.time()
        while not op.done:
            print(f"  等待 [{sid}] 渲染 ({time.time() - t0:.0f}s)...", flush=True)
            time.sleep(10)
            op = client.operations.get(op)

        gen_vid = op.response.generated_videos[0].video
        try:
            client.files.download(file=gen_vid, destination=str(out_mp4))
        except TypeError:
            client.files.download(file=gen_vid)
            gen_vid.save(str(out_mp4))
        print(f"[veo api ok] {out_mp4}", flush=True)

    mode_ingest(mf, only, write_snippet=write_snippet)


def _probe_clip(mp4: Path) -> dict:
    raw = subprocess.run(
        [
            FP, "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
            "-of", "json", str(mp4),
        ],
        capture_output=True, text=True, check=True,
    ).stdout
    info = json.loads(raw)
    vstream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
    return {
        "w": int(vstream.get("width", 0)),
        "h": int(vstream.get("height", 0)),
        "fps": vstream.get("r_frame_rate", "?"),
        "dur": float(info.get("format", {}).get("duration", 0.0)),
        "has_audio": has_audio,
    }


def _render_flow_sheet(clips: list[tuple[str, Path, float]], out_jpg: Path) -> None:
    tw, th = 480, round(480 * 16 / 9)
    gap, head = 12, 42
    ft = _load_font(22)
    cols = 3  # Start | Mid | End
    rows = len(clips)
    canvas = Image.new("RGB", (cols * tw + (cols + 1) * gap, rows * (th + head) + (rows + 1) * gap), "#16181C")
    draw = ImageDraw.Draw(canvas)

    with tempfile.TemporaryDirectory(prefix="flowchk_") as td:
        tdp = Path(td)
        for r_idx, (sid, mp4, dur) in enumerate(clips):
            pts = [
                ("start", min(0.15, max(0.0, dur * 0.1))),
                ("mid", max(0.05, dur * 0.5)),
                ("end", max(0.05, dur - 0.18)),
            ]
            y = gap + r_idx * (th + head + gap)
            for c_idx, (tag, ts) in enumerate(pts):
                frame_jpg = tdp / f"{sid}_{tag}.jpg"
                subprocess.run(
                    [FF, "-y", "-v", "error", "-ss", f"{ts:.3f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(frame_jpg)],
                    check=True,
                )
                x = gap + c_idx * (tw + gap)
                draw.text((x + 4, y + 6), f"{sid} · {tag} ({ts:.2f}s)", font=ft, fill="#FFD54A")
                if frame_jpg.is_file():
                    im = Image.open(frame_jpg).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                    canvas.paste(im, (x, y + head))

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    (ow, oh), q, nbytes = _save_under_limit(canvas, out_jpg, int(2.95 * 1024 * 1024))
    print(f"FLOW_SHEET_DONE {out_jpg} ({len(clips)} clips x3 | {ow}x{oh} | q={q} | {nbytes / 1024 / 1024:.2f} MB)")


def mode_ingest(mf: dict, only: set[str], write_snippet: bool = False) -> None:
    print("=== Google Flow 首尾帧视频入库质检 ===")
    ready: list[tuple[str, Path, float]] = []
    snippet_lines: list[str] = []
    cur_t = 0.0
    missing = 0

    for shot in mf.get("shots", []):
        sid = shot["id"]
        target_sec = float(shot.get("target_sec", 5.0))
        if only and sid not in only:
            cur_t = round(cur_t + target_sec, 2)
            continue

        mp4 = ROOT / "素材" / "视频" / f"{sid}.mp4"
        if not mp4.is_file():
            print(f"  [MISSING] {sid:14s} -> {mp4}")
            missing += 1
            cur_t = round(cur_t + target_sec, 2)
            continue

        meta = _probe_clip(mp4)
        notes = []
        if meta["h"] <= meta["w"]:
            notes.append("非竖屏")
        if meta["w"] < 720:
            notes.append(f"分辨率偏低({meta['w']}x{meta['h']})")
        if meta["dur"] < 1.0:
            notes.append(f"过短({meta['dur']:.2f}s)")
        tag = "WARN" if notes else "OK  "
        aud_note = "含音轨(prep自动去声)" if meta["has_audio"] else "纯画面"
        print(
            f"  [{tag}] {sid:14s} {meta['w']}x{meta['h']} @ {meta['fps']} | "
            f"片源 {meta['dur']:.2f}s / 目标 {target_sec:.2f}s | {aud_note}"
            + (f" | {'; '.join(notes)}" if notes else "")
        )
        ready.append((sid, mp4, meta["dur"]))

        a, b = cur_t, round(cur_t + target_sec, 2)
        rate = round(max(0.5, min(2.0, meta["dur"] / max(0.5, target_sec))), 3)
        rate_str = f", rate: {rate}" if abs(rate - 1.0) > 0.08 else ""
        snippet_lines.append(f"  sh('{sid}', {a:.2f}, {b:.2f}, {{ src: V + '{sid}.mp4', ss: 0, m: 'full'{rate_str} }});")
        cur_t = b

    if ready:
        _render_flow_sheet(ready, ROOT / "kf" / "flow_clips_check.jpg")
    if write_snippet and snippet_lines:
        print("\n=== 可直接粘贴进 film/shots.js 的镜头表草稿 ===")
        print("\n".join(snippet_lines))
    print(f"INGEST_FLOW_DONE ready={len(ready)} missing={missing}")


def main():
    ap = argparse.ArgumentParser(description="Google Flow / gflow-cli 首尾帧生视频与入库质检工具")
    ap.add_argument("--manifest", default="film/flow_manifest.json", help="首尾帧分镜清单 JSON 路径")
    ap.add_argument(
        "--mode",
        choices=["gflow", "export", "api", "ingest"],
        default="export",
        help="gflow=调gflow-cli首尾帧生视频; export=导出手册+run_gflow_videos.sh; api=官方Veo3.1 SDK; ingest=校验视频并出Start/Mid/End总览",
    )
    ap.add_argument("--only", nargs="*", default=[], help="仅处理指定镜头 id")
    ap.add_argument("--force", action="store_true", help="强制重新生成已有视频")
    ap.add_argument("--dry-run", action="store_true", help="gflow 模式仅打印命令与计划，不发起真实生成（零扣费）")
    ap.add_argument("--gflow-model", default="", help="覆盖 gflow 视频模型（推荐 veo-lite 或 omni-1.2）")
    ap.add_argument("--gflow-project", default="", help="可选 gflow Flow 项目 ID")
    ap.add_argument("--max-credits", type=int, default=None, help="gflow 单镜积分上限（传入 --max-credits）")
    ap.add_argument("--browser-visibility", choices=["headed", "auto", "headless"], default="", help="gflow 浏览器可见模式（首尾帧需 headed）")
    ap.add_argument("--model", default=os.environ.get("VEO_MODEL", "veo-3.1-generate-preview"), help="官方 API 模型名")
    ap.add_argument("--duration", type=int, default=None, choices=[4, 6, 8], help="单镜生成秒数（api 默认 6；gflow 默认随模型）")
    ap.add_argument("--resolution", default="720p", choices=["720p", "1080p"], help="API 生成分辨率")
    ap.add_argument("--write-shots-snippet", action="store_true", help="ingest 时打印 shots.js 镜头表草稿")
    args = ap.parse_args()

    mf = _load_manifest(ROOT / args.manifest)
    gf_cfg = mf.get("gflow", {})
    gflow_model = args.gflow_model or gf_cfg.get("video_model") or "veo-lite"
    gflow_project = args.gflow_project or gf_cfg.get("project") or ""
    vis = args.browser_visibility or gf_cfg.get("browser_visibility") or "headed"
    max_credits = args.max_credits if args.max_credits is not None else gf_cfg.get("max_credits")

    only = set(args.only)
    if args.mode == "export":
        mode_export(mf, only, gflow_model=gflow_model, gflow_project=gflow_project, vis=vis, duration=args.duration, max_credits=max_credits)
    elif args.mode == "gflow":
        mode_gflow(
            mf, only, force=args.force, model=gflow_model, project=gflow_project,
            vis=vis, duration=args.duration, max_credits=max_credits,
            dry_run=args.dry_run, write_snippet=args.write_shots_snippet,
        )
    elif args.mode == "api":
        mode_api(mf, only, force=args.force, model=args.model, duration=args.duration, resolution=args.resolution, write_snippet=args.write_shots_snippet)
    elif args.mode == "ingest":
        mode_ingest(mf, only, write_snippet=args.write_shots_snippet)


if __name__ == "__main__":
    main()
