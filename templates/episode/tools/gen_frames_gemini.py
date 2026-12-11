"""Gemini / Nano Banana 首尾帧生图工具（三模式：gflow-cli 驱动 Flow 配额 / export 网页提示词与脚本 / api 官方 SDK + 安全区校验）。

用法:
  python tools/gen_frames_gemini.py --mode gflow [--dry-run] [--only s01_hook]     # 调本机 gflow-cli 生成图片（配额走自己 Flow 账号）
  python tools/gen_frames_gemini.py --mode export                                   # 导出 资料/首尾帧提示词手册.md 与 资料/run_gflow_frames.sh
  python tools/gen_frames_gemini.py --mode check --safezone                         # 校验 9:16 尺寸并生成 kf/首尾帧总览_v1.jpg 与安全区检视图
  python tools/gen_frames_gemini.py --mode api [--only s01_hook] [--force]          # 通过 GEMINI_API_KEY 调官方 google-genai SDK 生图
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FONT, ROOT
from grid import _save_under_limit

os.chdir(ROOT)


def _load_font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    candidates = [
        FONT,
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for cand in candidates:
        if cand and Path(cand).is_file():
            try:
                return ImageFont.truetype(cand, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _load_manifest(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(
            f"未找到首尾帧清单: {path}\n提示: 可先复制 film/flow_manifest.example.json 或用 --style gemini-flow 初始化工程。"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def _flag(shot: dict, gf: dict, key: str, default: bool = True) -> bool:
    if key in shot and shot[key] is not None:
        return bool(shot[key])
    if key in gf and gf[key] is not None:
        return bool(gf[key])
    return default


def _resolve_ref_flags(mf: dict, shot: dict) -> tuple[bool, bool, bool]:
    gf = mf.get("gflow", {})
    return (
        _flag(shot, gf, "start_use_anchor", True),
        _flag(shot, gf, "end_use_anchor", True),
        _flag(shot, gf, "end_use_start_ref", True),
    )


def _build_refs(mf: dict, shot: dict, role: str, anchor_ref: str, start_ref: str) -> list[str]:
    start_use_anchor, end_use_anchor, end_use_start = _resolve_ref_flags(mf, shot)
    extra = list(shot.get("ref_images", []))
    if role == "start":
        return ([anchor_ref] if start_use_anchor else []) + extra
    refs: list[str] = []
    if end_use_anchor:
        refs.append(anchor_ref)
    if end_use_start:
        refs.append(start_ref)
    refs.extend(extra)
    return refs


def _compose_prompt(raw: str, mf: dict, role: str, prev_shot_id: str | None = None, shot: dict | None = None) -> str:
    style = mf.get("episode_style", {})
    shot_obj = shot or {}
    vis_dir = style.get("visual_direction", "").strip()
    if role == "start" and (shot_obj.get("start_visual_direction") or "").strip():
        vis_dir = shot_obj["start_visual_direction"].strip()
    parts = [
        vis_dir,
        style.get("lighting_camera", "").strip(),
        f"Color palette anchors: {', '.join(style.get('palette', []))}." if style.get("palette") else "",
        raw.strip(),
    ]
    if role == "end":
        _, _, end_use_start = _resolve_ref_flags(mf, shot_obj)
        if shot_obj.get("match_cut"):
            parts.append(
                "MATCH-CUT EDIT: Preserve ONLY the exact central object position, hand grip posture, and camera framing from the attached start frame while completely replacing the subject, clothing, tray material, and environment lighting as described above; leave zero remnants of the original subject."
            )
        elif end_use_start:
            parts.append(
                "CRITICAL CONTINUITY: Keep the exact same scene layout, camera angle, character identity, and physical textures as the attached start frame; change only the intended action, pose, or lighting described above."
            )
    elif role == "start" and prev_shot_id:
        parts.append(f"Matches previous shot ({prev_shot_id}) end frame seamlessly.")
    neg = mf.get("negative_guard", "").strip()
    if neg:
        parts.append(f"CONSTRAINTS: {neg}.")
    return " ".join(p for p in parts if p)


def _anchor_path(mf: dict) -> Path:
    rel = mf.get("style_anchor", {}).get("file") or "素材/首尾帧/style_anchor.png"
    return ROOT / rel


def _shot_paths(shot_id: str) -> tuple[Path, Path]:
    base = ROOT / "素材" / "首尾帧"
    return base / f"{shot_id}_start.png", base / f"{shot_id}_end.png"


def _build_gflow_image_cmd(
    gflow_bin: str,
    prompt: str,
    out_rel: str,
    model: str,
    refs: list[str],
    vis: str,
    project: str,
) -> list[str]:
    if refs:
        cmd = [gflow_bin, "image", "i2i", prompt]
        for ref in refs:
            cmd += ["--ref", ref]
    else:
        cmd = [gflow_bin, "image", "t2i", prompt]
    cmd += ["--model", model, "--aspect", "9:16", "--browser-visibility", vis]
    if project:
        cmd += ["--project", project]
    cmd += ["--out-file", out_rel]
    return cmd


def _shell_cmd(cmd: list[str]) -> str:
    return " ".join(shlex.quote(c) for c in cmd)


def mode_export(mf: dict, only: set[str], gflow_model: str, gflow_project: str, vis: str) -> None:
    out_md = ROOT / "资料" / "首尾帧提示词手册.md"
    out_sh = ROOT / "资料" / "run_gflow_frames.sh"
    out_md.parent.mkdir(parents=True, exist_ok=True)
    (ROOT / "素材" / "首尾帧").mkdir(parents=True, exist_ok=True)

    style = mf.get("episode_style", {})
    anchor_rel = mf.get("style_anchor", {}).get("file") or "素材/首尾帧/style_anchor.png"
    anchor_prompt = _compose_prompt(mf.get("style_anchor", {}).get("prompt", ""), mf, "anchor")
    anchor_cmd = _shell_cmd(_build_gflow_image_cmd("gflow", anchor_prompt, anchor_rel, gflow_model, [], vis, gflow_project))

    lines = [
        "# Gemini / Nano Banana 首尾帧生成提示词手册（gflow-cli + 网页双用版）",
        "",
        "## 本期画风定位",
        f"- **主题定位**：{style.get('theme_name', '未命名')}",
        f"- **美术质感**：{style.get('visual_direction', '')}",
        f"- **镜头光影**：{style.get('lighting_camera', '')}",
        f"- **色板锚点**：`{', '.join(style.get('palette', []))}`",
        "",
        "> **执行方式**（任选其一，去 AI 塑料感 + 锁死首尾帧一致性）：",
        "> - **推荐（本机已安装并登录 `gflow-cli`）**：先跑 `python tools/gen_frames_gemini.py --mode gflow --dry-run` 预演，确认无误去掉 `--dry-run`（或直接运行 `bash 资料/run_gflow_frames.sh`）；图片在 Flow 中**不消耗视频积分**；",
        "> - **手动网页版**：把提示词与参考图依次拖入 Gemini / Flow 网页端生成并按路径保存；完成后统一跑 `python tools/gen_frames_gemini.py --mode check --safezone` 验收。",
        "",
        "---",
        "",
        "## 0. 全局视觉锚点图（`style_anchor`）",
        f"- **保存路径**：`{anchor_rel}`",
        "- **参考图**：无（首个生成并人工拍板）",
        "",
        "```text",
        anchor_prompt,
        "```",
        "",
        "```bash",
        anchor_cmd,
        "```",
        "",
        "---",
        "",
        "## 各镜头首尾帧清单",
        "",
    ]

    sh_lines = [
        "#!/usr/bin/env bash",
        "# 由 tools/gen_frames_gemini.py --mode export 自动生成：使用 gflow-cli 逐镜生成 9:16 首尾帧",
        "set -e",
        'cd "$(dirname "$0")/.."',
        "mkdir -p 素材/首尾帧",
        "",
        f'if [ ! -f {shlex.quote(anchor_rel)} ]; then',
        f"  {anchor_cmd}",
        "fi",
        "",
    ]

    shots = mf.get("shots", [])
    prev_id = None
    for idx, shot in enumerate(shots, 1):
        sid = shot["id"]
        if only and sid not in only:
            prev_id = sid
            continue
        start_rel = f"素材/首尾帧/{sid}_start.png"
        end_rel = f"素材/首尾帧/{sid}_end.png"
        chained = bool(shot.get("chain_prev_end")) and prev_id is not None

        lines.append(f"### {idx}. `{sid}` · {shot.get('title', sid)}（目标 `{shot.get('target_sec', 5.0)}s`）")
        if shot.get("overlay_note"):
            lines.append(f"- **后期叠层规划**：{shot['overlay_note']}")
        lines.append("")

        if chained:
            prev_end_rel = f"素材/首尾帧/{prev_id}_end.png"
            lines.append(
                f"- **首帧（Start Frame）`{start_rel}`**：已开启首尾连续接力（`chain_prev_end: true`），**直接复制上一镜头尾帧 `{prev_end_rel}`**，零跳变衔接："
            )
            lines += ["```bash", f"cp -f {shlex.quote(prev_end_rel)} {shlex.quote(start_rel)}", "```", ""]
            sh_lines += [
                f'if [ ! -f {shlex.quote(start_rel)} ]; then',
                f"  cp -f {shlex.quote(prev_end_rel)} {shlex.quote(start_rel)}",
                "fi",
            ]
        else:
            refs = _build_refs(mf, shot, "start", anchor_rel, start_rel)
            sprompt = _compose_prompt(shot.get("start_prompt", ""), mf, "start", shot=shot)
            scmd = _shell_cmd(_build_gflow_image_cmd("gflow", sprompt, start_rel, gflow_model, refs, vis, gflow_project))
            ref_desc = ", ".join(refs) if refs else "无参考图（t2i）"
            lines.append(f"- **首帧（Start Frame）**：保存到 `{start_rel}`（参考图：`{ref_desc}`）")
            lines += ["```text", sprompt, "```", "", "```bash", scmd, "```", ""]
            sh_lines += [
                f'if [ ! -f {shlex.quote(start_rel)} ]; then',
                f"  {scmd}",
                "fi",
            ]

        end_refs = _build_refs(mf, shot, "end", anchor_rel, start_rel)
        eprompt = _compose_prompt(shot.get("end_prompt", ""), mf, "end", prev_id if chained else None, shot=shot)
        ecmd = _shell_cmd(_build_gflow_image_cmd("gflow", eprompt, end_rel, gflow_model, end_refs, vis, gflow_project))
        end_ref_desc = ", ".join(end_refs) if end_refs else "无参考图（t2i）"
        lines.append(f"- **尾帧（End Frame）**：保存到 `{end_rel}`（参考图：`{end_ref_desc}`）")
        lines += ["```text", eprompt, "```", "", "```bash", ecmd, "```", ""]
        sh_lines += [
            f'if [ ! -f {shlex.quote(end_rel)} ]; then',
            f"  {ecmd}",
            "fi",
            "",
        ]
        prev_id = sid

    sh_lines.append('python tools/gen_frames_gemini.py --mode check --safezone')
    out_md.write_text("\n".join(lines), encoding="utf-8")
    out_sh.write_text("\n".join(sh_lines) + "\n", encoding="utf-8")
    try:
        out_sh.chmod(0o755)
    except Exception:
        pass
    print(f"EXPORT_FRAMES_DONE -> {out_md} & {out_sh}")


def _normalize_output_to_png(out_p: Path, overwrite: bool = False) -> bool:
    """若 gflow 按响应格式写成 .jpg/.jpeg/.webp，则统一转为预期的 .png 路径。"""
    if out_p.suffix.lower() != ".png":
        return out_p.is_file()
    for ext in (".jpg", ".jpeg", ".webp"):
        sib = out_p.with_suffix(ext)
        if sib.is_file():
            if overwrite or not out_p.is_file() or sib.stat().st_mtime > out_p.stat().st_mtime:
                with Image.open(sib) as im:
                    im.convert("RGB").save(out_p, format="PNG")
                sib.unlink(missing_ok=True)
                print(f"[normalize] {sib.name} -> {out_p.name}", flush=True)
            return out_p.is_file()
    return out_p.is_file()


def mode_gflow(
    mf: dict,
    only: set[str],
    force: bool,
    model: str,
    project: str,
    vis: str,
    dry_run: bool,
    safezone: bool,
    start_only: bool = False,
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
                "若只看生成计划，可先加 `--dry-run` 预演；或使用 `--mode export` / `--mode api`。"
            )

    anchor_rel = mf.get("style_anchor", {}).get("file") or "素材/首尾帧/style_anchor.png"
    anchor_p = ROOT / anchor_rel
    if not dry_run:
        anchor_p.parent.mkdir(parents=True, exist_ok=True)

    def _run_step(cmd: list[str], out_p: Path, label: str) -> None:
        if not dry_run and not force:
            _normalize_output_to_png(out_p)
        if out_p.is_file() and not force:
            print(f"[cached] {out_p}", flush=True)
            return
        if dry_run:
            print(f"[DRY-RUN {label}] {_shell_cmd(cmd)}", flush=True)
            return
        print(f"[gflow {label}] -> {out_p}", flush=True)
        r = subprocess.run(cmd, cwd=str(ROOT))
        if r.returncode != 0:
            raise SystemExit(f"gflow {label} 失败（退出码 {r.returncode}），已停止后续步骤。")
        if not _normalize_output_to_png(out_p, overwrite=True):
            raise SystemExit(f"gflow {label} 虽退出码 0，但未找到输出图片: {out_p}")

    anchor_prompt = _compose_prompt(mf.get("style_anchor", {}).get("prompt", ""), mf, "anchor")
    _run_step(
        _build_gflow_image_cmd(gflow_bin, anchor_prompt, anchor_rel, model, [], vis, project),
        anchor_p,
        "style_anchor",
    )

    prev_end_rel: str | None = None
    prev_end_p: Path | None = None
    prev_id: str | None = None
    for shot in mf.get("shots", []):
        sid = shot["id"]
        start_rel = f"素材/首尾帧/{sid}_start.png"
        end_rel = f"素材/首尾帧/{sid}_end.png"
        start_p, end_p = ROOT / start_rel, ROOT / end_rel
        if only and sid not in only:
            prev_end_rel, prev_end_p, prev_id = end_rel, end_p, sid
            continue

        if shot.get("chain_prev_end") and prev_end_rel and (dry_run or (prev_end_p and prev_end_p.is_file())):
            if start_p.is_file() and not force:
                print(f"[cached] {start_p}", flush=True)
            elif dry_run:
                print(f"[DRY-RUN {sid}_start (chain_prev_end)] cp -f {shlex.quote(prev_end_rel)} {shlex.quote(start_rel)}", flush=True)
            else:
                shutil.copy2(prev_end_p, start_p)
                print(f"[chain_prev_end] {prev_end_p.name} -> {start_p.name}", flush=True)
        else:
            refs = _build_refs(mf, shot, "start", anchor_rel, start_rel)
            sprompt = _compose_prompt(shot.get("start_prompt", ""), mf, "start", shot=shot)
            _run_step(_build_gflow_image_cmd(gflow_bin, sprompt, start_rel, model, refs, vis, project), start_p, f"{sid}_start")

        if not (start_only or shot.get("start_only")):
            end_refs = _build_refs(mf, shot, "end", anchor_rel, start_rel)
            eprompt = _compose_prompt(shot.get("end_prompt", ""), mf, "end", prev_id, shot=shot)
            _run_step(_build_gflow_image_cmd(gflow_bin, eprompt, end_rel, model, end_refs, vis, project), end_p, f"{sid}_end")

        prev_end_rel, prev_end_p, prev_id = end_rel, end_p, sid

    if not dry_run:
        mode_check(mf, only, safezone=safezone, start_only=start_only)
    else:
        print("GFLOW_FRAMES_DRY_RUN_OK")


def _extract_image_bytes(resp) -> bytes:
    candidates = getattr(resp, "candidates", None) or []
    for cand in candidates:
        content = getattr(cand, "content", None)
        for part in (getattr(content, "parts", None) or []):
            inline = getattr(part, "inline_data", None)
            if inline is not None and getattr(inline, "data", None):
                data = inline.data
                return base64.b64decode(data) if isinstance(data, str) else bytes(data)
    gen_imgs = getattr(resp, "generated_images", None) or []
    for item in gen_imgs:
        img_obj = getattr(item, "image", None)
        if img_obj is not None and getattr(img_obj, "image_bytes", None):
            return bytes(img_obj.image_bytes)
    raise RuntimeError("Gemini 响应中未找到图像字节，请检查模型名称与提示词是否触发安全拦截。")


def _mime_for(p: Path) -> str:
    s = p.suffix.lower()
    if s in (".jpg", ".jpeg"):
        return "image/jpeg"
    if s == ".webp":
        return "image/webp"
    return "image/png"


def mode_api(mf: dict, only: set[str], force: bool, model: str, safezone: bool, start_only: bool = False) -> None:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise SystemExit(
            "未配置 GEMINI_API_KEY（或 GOOGLE_API_KEY）。\n"
            "• 若使用 Google Flow 账号积分：请使用 `--mode gflow` 或 `--mode export`；\n"
            "• 若走官方 API：请在 `.env` 中配置 `GEMINI_API_KEY=...`。"
        )
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise SystemExit(
            f"缺少 Python 依赖 google-genai ({exc})。\n"
            "请运行 `pip install google-genai` 后再使用 `--mode api`；或改用 `--mode gflow` / `--mode export`。"
        )

    client = genai.Client(api_key=api_key)

    def _call_img(prompt: str, refs: list[Path], out_path: Path) -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        contents: list = []
        for r in refs:
            if r.is_file():
                contents.append(types.Part.from_bytes(data=r.read_bytes(), mime_type=_mime_for(r)))
        contents.append(prompt)
        resp = client.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"],
                image_config=types.ImageConfig(aspect_ratio="9:16"),
            ),
        )
        raw = _extract_image_bytes(resp)
        with Image.open(io.BytesIO(raw)) as im:
            im.convert("RGB").save(out_path, format="PNG")
        print(f"[gemini api ok] {out_path}", flush=True)

    anchor_rel = mf.get("style_anchor", {}).get("file") or "素材/首尾帧/style_anchor.png"
    anchor_p = ROOT / anchor_rel
    if force or not anchor_p.is_file():
        print(f"生成视觉锚点 {anchor_p} ({model})...", flush=True)
        _call_img(_compose_prompt(mf.get("style_anchor", {}).get("prompt", ""), mf, "anchor"), [], anchor_p)
    else:
        print(f"[cached] {anchor_p}", flush=True)

    prev_end_p: Path | None = None
    prev_id: str | None = None
    for shot in mf.get("shots", []):
        sid = shot["id"]
        start_p, end_p = _shot_paths(sid)
        if only and sid not in only:
            prev_end_p, prev_id = end_p, sid
            continue

        if shot.get("chain_prev_end") and prev_end_p and prev_end_p.is_file():
            start_p.parent.mkdir(parents=True, exist_ok=True)
            if force or not start_p.is_file():
                shutil.copy2(prev_end_p, start_p)
                print(f"[chain_prev_end] {prev_end_p.name} -> {start_p.name}", flush=True)
        elif force or not start_p.is_file():
            refs = [ROOT / r for r in _build_refs(mf, shot, "start", anchor_rel, f"素材/首尾帧/{sid}_start.png")]
            print(f"生成首帧 {start_p.name}...", flush=True)
            _call_img(_compose_prompt(shot.get("start_prompt", ""), mf, "start", shot=shot), refs, start_p)
        else:
            print(f"[cached] {start_p}", flush=True)

        if not (start_only or shot.get("start_only")):
            if force or not end_p.is_file():
                refs = [ROOT / r for r in _build_refs(mf, shot, "end", anchor_rel, f"素材/首尾帧/{sid}_start.png")]
                print(f"生成尾帧 {end_p.name}...", flush=True)
                _call_img(_compose_prompt(shot.get("end_prompt", ""), mf, "end", prev_id, shot=shot), refs, end_p)
            else:
                print(f"[cached] {end_p}", flush=True)

        prev_end_p, prev_id = end_p, sid

    mode_check(mf, only, safezone=safezone, start_only=start_only)


def _render_frame_grid(items: list[tuple[str, Path]], out_path: Path, safezone: bool = False) -> None:
    cols = 4 if len(items) in (4, 7, 8) else (3 if len(items) in (3, 5, 6) else min(5, len(items)))
    tw = 720 if len(items) <= 8 else 540
    th = round(tw * 16 / 9)
    gap = max(10, round(tw * 0.02))
    head = max(44, round(tw * 0.075))
    ft_lbl = _load_font(max(24, round(head * 0.60)))
    ft_sz = _load_font(max(16, round(tw * 0.036)))

    rows = (len(items) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw + (cols + 1) * gap, rows * (th + head) + (rows + 1) * gap), "#1B1D20")
    draw = ImageDraw.Draw(canvas)

    for i, (label, fp) in enumerate(items):
        x = gap + (i % cols) * (tw + gap)
        y = gap + (i // cols) * (th + head + gap)
        draw.text((x + 6, y + max(4, (head - 24) // 2)), label, font=ft_lbl, fill="#FFD54A")
        im = Image.open(fp).convert("RGBA").resize((tw, th), Image.Resampling.LANCZOS)
        if safezone:
            ov = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            top_h = round(th * 0.12)
            bot_y = round(th * 0.78)
            od.rectangle([0, 0, tw, top_h], fill=(56, 189, 248, 65))
            od.line([0, top_h, tw, top_h], fill=(56, 189, 248, 220), width=3)
            od.text((12, 10), "TOP 12% HUD SAFE", font=ft_sz, fill=(224, 244, 255, 240))
            od.rectangle([0, bot_y, tw, th], fill=(255, 107, 53, 72))
            od.line([0, bot_y, tw, bot_y], fill=(255, 107, 53, 220), width=3)
            od.text((12, bot_y + 10), "BOTTOM 22% CAPTION BAND", font=ft_sz, fill=(255, 232, 220, 240))
            im = Image.alpha_composite(im, ov)
        canvas.paste(im.convert("RGB"), (x, y + head))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    (ow, oh), q, nbytes = _save_under_limit(canvas, out_path, int(2.95 * 1024 * 1024))
    print(f"FRAME_GRID_DONE {out_path} ({len(items)} frames | {ow}x{oh} | q={q} | {nbytes / 1024 / 1024:.2f} MB)")


def mode_check(mf: dict, only: set[str], safezone: bool = False, start_only: bool = False) -> None:
    items_to_audit: list[tuple[str, Path]] = [("style_anchor", _anchor_path(mf))]
    for shot in mf.get("shots", []):
        sid = shot["id"]
        if only and sid not in only:
            continue
        sp, ep = _shot_paths(sid)
        items_to_audit.append((f"{sid}_start", sp))
        if not (start_only or shot.get("start_only")):
            items_to_audit.append((f"{sid}_end", ep))

    ok_items: list[tuple[str, Path]] = []
    missing = 0
    warn = 0
    print("=== Gemini / Nano Banana 首尾帧图片校验 ===")
    for label, fp in items_to_audit:
        if not fp.is_file():
            _normalize_output_to_png(fp)
        if not fp.is_file():
            print(f"  [MISSING] {label:20s} -> {fp}")
            missing += 1
            continue
        with Image.open(fp) as im:
            w, h = im.size
        ratio_err = abs((w / max(1, h)) - (9.0 / 16.0))
        notes = []
        if ratio_err > 0.06:
            notes.append(f"非9:16比例({w / max(1, h):.3f})")
        if w < 720:
            notes.append(f"宽度过低({w}px<720px)")
        if h <= w:
            notes.append("非竖屏")
        if notes:
            warn += 1
            print(f"  [WARN]    {label:20s} {w}x{h} | {', '.join(notes)}")
        else:
            print(f"  [OK]      {label:20s} {w}x{h}")
        ok_items.append((label, fp))

    if ok_items:
        _render_frame_grid(ok_items, ROOT / "kf" / "首尾帧总览_v1.jpg", safezone=False)
        if safezone:
            _render_frame_grid(ok_items, ROOT / "kf" / "首尾帧安全区检视.jpg", safezone=True)
    print(f"CHECK_FRAMES_DONE total={len(items_to_audit)} present={len(ok_items)} missing={missing} warn={warn}")


def main():
    ap = argparse.ArgumentParser(description="Gemini / gflow-cli 首尾帧生图与校验工具")
    ap.add_argument("--manifest", default="film/flow_manifest.json", help="首尾帧分镜清单 JSON 路径")
    ap.add_argument(
        "--mode",
        choices=["gflow", "export", "api", "check"],
        default="export",
        help="gflow=调gflow-cli生图; export=导出提示词手册+run_gflow_frames.sh; api=调官方Gemini SDK; check=尺寸与安全区校验",
    )
    ap.add_argument("--only", nargs="*", default=[], help="仅处理指定镜头 id")
    ap.add_argument("--force", action="store_true", help="强制覆盖已有图片")
    ap.add_argument("--dry-run", action="store_true", help="gflow 模式仅打印命令与计划，不实际执行")
    ap.add_argument("--gflow-model", default="", help="覆盖 gflow 图片模型（如 nano2 / nano-pro / nano3）")
    ap.add_argument("--gflow-project", default="", help="可选 gflow Flow 项目 ID")
    ap.add_argument("--browser-visibility", choices=["headed", "auto", "headless"], default="", help="gflow 浏览器可见模式")
    ap.add_argument("--model", default=os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image"), help="官方 API 生图模型名")
    ap.add_argument("--safezone", action="store_true", help="check 模式叠加顶部12%%角标与底部22%%字幕安全区")
    ap.add_argument("--start-only", action="store_true", help="仅生成与校验首帧，跳过尾帧")
    args = ap.parse_args()

    mf = _load_manifest(ROOT / args.manifest)
    gf_cfg = mf.get("gflow", {})
    gflow_model = args.gflow_model or gf_cfg.get("image_model") or "nano2"
    gflow_project = args.gflow_project or gf_cfg.get("project") or ""
    vis = args.browser_visibility or gf_cfg.get("browser_visibility") or "headed"

    only = set(args.only)
    if args.mode == "export":
        mode_export(mf, only, gflow_model=gflow_model, gflow_project=gflow_project, vis=vis)
    elif args.mode == "gflow":
        mode_gflow(mf, only, force=args.force, model=gflow_model, project=gflow_project, vis=vis, dry_run=args.dry_run, safezone=args.safezone, start_only=args.start_only)
    elif args.mode == "api":
        mode_api(mf, only, force=args.force, model=args.model, safezone=args.safezone, start_only=args.start_only)
    elif args.mode == "check":
        mode_check(mf, only, safezone=args.safezone, start_only=args.start_only)


if __name__ == "__main__":
    main()
