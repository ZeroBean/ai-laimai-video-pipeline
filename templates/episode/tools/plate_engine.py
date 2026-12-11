#!/usr/bin/env python3
"""B-mode State-Plate Video Engine for fast, deterministic documentary shorts.

Direct NumPy + Pillow -> FFmpeg rawvideo pipe (1080x1920 @ 30fps by default)
with overscan camera rig, fast story transitions, content-addressed shot cache,
procedural ambience/Foley, two-pass -14 LUFS loudnorm, and audit contact sheet.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from cfg import FF, FONT, FP, ROOT  # noqa: E402
from grid import _save_under_limit  # noqa: E402

ENGINE_VERSION = "bmode-v1.0"
AUDIO_SR = 48000

_FONT_CACHE: dict[tuple[str, int, int], ImageFont.FreeTypeFont] = {}


def _even(v: int) -> int:
    return max(2, int(round(v / 2.0)) * 2)


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _smoothstep(x: float) -> float:
    t = _clamp(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _load_font(size: int, style: str = "bold") -> ImageFont.FreeTypeFont:
    candidates: list[tuple[str, int]] = []
    if style == "serif":
        candidates.extend([
            ("/System/Library/Fonts/Supplemental/Songti.ttc", 0),
            ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2),
        ])
    elif style == "regular":
        candidates.extend([
            ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0),
            ("/System/Library/Fonts/STHeiti Light.ttc", 1),
            ("/System/Library/Fonts/STHeiti Medium.ttc", 1),
        ])
    else:
        candidates.extend([
            ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2),
            ("/System/Library/Fonts/STHeiti Medium.ttc", 1),
            ("/System/Library/Fonts/Supplemental/Songti.ttc", 0),
        ])
    if FONT:
        candidates.append((str(FONT), 0))

    for path, idx in candidates:
        key = (path, idx, size)
        if key in _FONT_CACHE:
            return _FONT_CACHE[key]
        if os.path.exists(path):
            try:
                f = ImageFont.truetype(path, size=size, index=idx)
                _FONT_CACHE[key] = f
                return f
            except Exception:
                continue
    return ImageFont.load_default()


def _resolve_path(p: str | Path, base_dir: Path | None = None) -> Path:
    path = Path(p)
    if path.is_absolute():
        return path
    if (ROOT / path).exists():
        return (ROOT / path).resolve()
    if base_dir is not None and (base_dir / path).exists():
        return (base_dir / path).resolve()
    return (ROOT / path).resolve()


def _file_sig(path: Path) -> dict[str, Any]:
    st = path.stat()
    return {"path": str(path.resolve()), "size": st.st_size, "mtime_ns": st.st_mtime_ns}


def _ffprobe_video_info(path: Path) -> dict[str, Any]:
    cmd = [
        FP, "-v", "error", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,nb_read_frames,nb_frames,r_frame_rate,codec_name",
        "-show_entries", "format=duration",
        "-of", "json", str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        return {}
    try:
        data = json.loads(res.stdout)
        streams = data.get("streams") or []
        s0 = streams[0] if streams else {}
        nf = s0.get("nb_read_frames") or s0.get("nb_frames") or 0
        return {
            "width": int(s0.get("width", 0)),
            "height": int(s0.get("height", 0)),
            "frames": int(nf),
            "r_frame_rate": s0.get("r_frame_rate", ""),
            "codec": s0.get("codec_name", ""),
            "duration": float((data.get("format") or {}).get("duration", 0.0)),
        }
    except Exception:
        return {}


def _prepare_overscan_plate(img_path: Path, target_w: int, target_h: int, os_factor: float) -> Image.Image:
    os_w = _even(int(math.ceil(target_w * os_factor)))
    os_h = _even(int(math.ceil(target_h * os_factor)))
    with Image.open(img_path) as im:
        rgb = im.convert("RGB")
        iw, ih = rgb.size
        scale = max(os_w / iw, os_h / ih)
        rw = max(os_w, int(math.ceil(iw * scale)))
        rh = max(os_h, int(math.ceil(ih * scale)))
        resized = rgb.resize((rw, rh), Image.Resampling.LANCZOS)
        left = max(0, (rw - os_w) // 2)
        top = max(0, (rh - os_h) // 2)
        return resized.crop((left, top, left + os_w, top + os_h))


def _camera_crop_arr(
    plate: Image.Image,
    target_w: int,
    target_h: int,
    zoom: float,
    pan_x_px: float,
    pan_y_px: float,
    breathe_px: float,
    t_global: float,
    phase: float = 0.0,
) -> np.ndarray:
    os_w, os_h = plate.size
    z = max(1.0, zoom)
    margin = 1.08
    crop_w = max(2, min(os_w, int(round(os_w / (z * margin)))))
    crop_h = max(2, min(os_h, int(round(crop_w * (target_h / target_w)))))
    if crop_h > os_h:
        crop_h = os_h
        crop_w = max(2, min(os_w, int(round(crop_h * (target_w / target_h)))))

    bx = breathe_px * math.sin(2.0 * math.pi * 0.42 * t_global + phase)
    by = breathe_px * math.cos(2.0 * math.pi * 0.31 * t_global + phase * 1.7)
    cx = os_w * 0.5 + pan_x_px + bx
    cy = os_h * 0.5 + pan_y_px + by

    x0 = int(round(_clamp(cx - crop_w * 0.5, 0.0, float(os_w - crop_w))))
    y0 = int(round(_clamp(cy - crop_h * 0.5, 0.0, float(os_h - crop_h))))
    cropped = plate.crop((x0, y0, x0 + crop_w, y0 + crop_h))
    if cropped.size != (target_w, target_h):
        cropped = cropped.resize((target_w, target_h), Image.Resampling.BILINEAR)
    return np.asarray(cropped, dtype=np.uint8)


def _build_scrim_overlay(w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Precompute vertical dark scrims for top 14% HUD and bottom 26% subtitles."""
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    top_alpha = np.clip((0.15 - y) / 0.15, 0.0, 1.0) ** 1.6 * 0.52
    bot_alpha = np.clip((y - 0.72) / 0.28, 0.0, 1.0) ** 1.35 * 0.74
    alpha = np.clip(top_alpha + bot_alpha, 0.0, 0.80)
    keep = (1.0 - alpha)[..., None]  # broadcast to (h, 1, 1)
    # Subtle warm dark cinema tint in scrim
    scrim_rgb = np.zeros((1, 1, 3), dtype=np.float32)
    scrim_rgb[..., 0] = 6.0
    scrim_rgb[..., 1] = 8.0
    scrim_rgb[..., 2] = 12.0
    add_term = (alpha[..., None] * scrim_rgb).astype(np.float32)
    return keep, add_term


def _build_grain_sheet(w: int, h: int, amp: float, seed: int = 42) -> np.ndarray:
    pad = 64
    rng = np.random.default_rng(seed)
    # Slightly clustered 35mm-like luminance grain
    fine = rng.normal(0.0, amp, size=(h + pad, w + pad)).astype(np.float32)
    return np.clip(np.round(fine), -amp * 2.5, amp * 2.5).astype(np.int16)


def _flatten_subtitles(
    timeline_data: list[dict[str, Any]],
    plan_highlights: list[dict[str, str]],
) -> list[dict[str, Any]]:
    subs: list[dict[str, Any]] = []
    for beat in timeline_data:
        for item in beat.get("scr") or []:
            t0 = float(item.get("t", 0.0))
            t1 = float(item.get("e", t0))
            if t1 <= t0:
                continue
            lines: list[str] = []
            for pair in item.get("p") or []:
                for seg in pair:
                    s = str(seg or "").strip()
                    if s:
                        lines.append(s)
            if not lines:
                continue
            subs.append({
                "t": t0,
                "e": t1,
                "lines": lines,
                "highlights": plan_highlights,
            })
    return subs


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    if draw.textlength(text, font=font) <= max_w:
        return [text]
    lines: list[str] = []
    cur = ""
    for ch in text:
        cand = cur + ch
        if draw.textlength(cand, font=font) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def _tokenize_highlights(line: str, highlights: list[dict[str, str]], default_color: str) -> list[tuple[str, str]]:
    if not highlights:
        return [(line, default_color)]
    patterns = [re.escape(h["match"]) for h in highlights if h.get("match")]
    if not patterns:
        return [(line, default_color)]
    color_map = {h["match"]: h.get("color", "#FFD166") for h in highlights if h.get("match")}
    regex = re.compile("(" + "|".join(patterns) + ")")
    parts = regex.split(line)
    out: list[tuple[str, str]] = []
    for part in parts:
        if not part:
            continue
        out.append((part, color_map.get(part, default_color)))
    return out


def _draw_styled_line(
    draw: ImageDraw.ImageDraw,
    cx: float,
    y: float,
    spans: list[tuple[str, str]],
    font: ImageFont.FreeTypeFont,
    stroke_w: int,
    alpha: int,
) -> None:
    total_w = sum(draw.textlength(txt, font=font) for txt, _ in spans)
    x = cx - total_w * 0.5
    shadow_offset = max(2, stroke_w)
    for txt, hex_col in spans:
        w_txt = draw.textlength(txt, font=font)
        col = hex_col.lstrip("#")
        r, g, b = int(col[0:2], 16), int(col[2:4], 16), int(col[4:6], 16)
        # Soft drop shadow
        draw.text(
            (x, y + shadow_offset),
            txt,
            font=font,
            fill=(0, 0, 0, int(alpha * 0.65)),
            stroke_width=stroke_w,
            stroke_fill=(0, 0, 0, int(alpha * 0.65)),
        )
        # Crisp outlined text
        draw.text(
            (x, y),
            txt,
            font=font,
            fill=(r, g, b, alpha),
            stroke_width=stroke_w,
            stroke_fill=(10, 12, 16, alpha),
        )
        x += w_txt


def _render_hud_and_subtitles(
    w: int,
    h: int,
    t: float,
    total_dur: float,
    subtitles: list[dict[str, Any]],
    badges: list[dict[str, Any]],
    hook_title: dict[str, Any] | None,
    watermark: dict[str, Any] | None,
    progress_bar: bool,
) -> np.ndarray | None:
    """Return RGBA overlay array (h, w, 4) or None if empty."""
    # Pre-check if anything is active at time t
    active_sub = next((s for s in subtitles if s["t"] <= t < s["e"]), None)
    active_badge = next((b for b in badges if float(b["start"]) <= t < float(b["end"])), None)
    active_hook = (
        hook_title
        if (hook_title and float(hook_title.get("start", 0.0)) <= t < float(hook_title.get("end", 0.0)))
        else None
    )

    if not active_sub and not active_badge and not active_hook and not watermark and not progress_bar:
        return None

    scale = w / 1080.0
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)

    # 1. Top 4px progress bar
    if progress_bar and total_dur > 0:
        bar_h = max(2, int(round(4 * scale)))
        draw.rectangle([0, 0, w, bar_h], fill=(255, 255, 255, 38))
        prog_w = int(round(_clamp(t / total_dur, 0.0, 1.0) * w))
        if prog_w > 0:
            draw.rectangle([0, 0, prog_w, bar_h], fill=(255, 209, 102, 235))

    # 2. Top-left timed badge pill
    if active_badge:
        b_s = float(active_badge["start"])
        b_e = float(active_badge["end"])
        fade_in = _clamp((t - b_s) / 0.18, 0.0, 1.0)
        fade_out = _clamp((b_e - t) / 0.18, 0.0, 1.0)
        alpha = int(round(255 * min(fade_in, fade_out)))
        if alpha > 4:
            font_b = _load_font(max(12, int(round(26 * scale))), "bold")
            txt = str(active_badge.get("text", "")).strip()
            dot_col = str(active_badge.get("dot_color", "#FFD166")).lstrip("#")
            dr, dg, db = int(dot_col[0:2], 16), int(dot_col[2:4], 16), int(dot_col[4:6], 16)
            pad_x = int(round(20 * scale))
            pad_y = int(round(11 * scale))
            dot_r = max(3, int(round(6 * scale)))
            gap = int(round(12 * scale))
            bbox = draw.textbbox((0, 0), txt, font=font_b)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            pill_w = pad_x * 2 + dot_r * 2 + gap + tw
            pill_h = pad_y * 2 + th
            x0 = int(round(44 * scale))
            y0 = int(round(56 * scale))
            radius = pill_h // 2
            draw.rounded_rectangle(
                [x0, y0, x0 + pill_w, y0 + pill_h],
                radius=radius,
                fill=(14, 16, 22, int(alpha * 0.72)),
                outline=(255, 255, 255, int(alpha * 0.18)),
                width=max(1, int(round(1.5 * scale))),
            )
            dcx = x0 + pad_x + dot_r
            dcy = y0 + pill_h // 2
            draw.ellipse([dcx - dot_r, dcy - dot_r, dcx + dot_r, dcy + dot_r], fill=(dr, dg, db, alpha))
            draw.text(
                (x0 + pad_x + dot_r * 2 + gap, y0 + pad_y - bbox[1]),
                txt,
                font=font_b,
                fill=(242, 245, 250, alpha),
            )

    # 3. Top-right muted channel tag
    if watermark and watermark.get("text"):
        wm_txt = str(watermark["text"])
        font_wm = _load_font(max(11, int(round(23 * scale))), "regular")
        bbox = draw.textbbox((0, 0), wm_txt, font=font_wm)
        tw = bbox[2] - bbox[0]
        x_wm = w - int(round(44 * scale)) - tw
        y_wm = int(round(66 * scale)) - bbox[1]
        draw.text(
            (x_wm, y_wm),
            wm_txt,
            font=font_wm,
            fill=(255, 255, 255, 138),
            stroke_width=max(1, int(round(2 * scale))),
            stroke_fill=(0, 0, 0, 120),
        )

    # 4. Top-safe centered hook title
    if active_hook and active_hook.get("text"):
        hs = float(active_hook["start"])
        he = float(active_hook["end"])
        fade_in = _clamp((t - hs) / 0.22, 0.0, 1.0)
        fade_out = _clamp((he - t) / 0.30, 0.0, 1.0)
        alpha = int(round(255 * min(fade_in, fade_out)))
        if alpha > 4:
            font_hk = _load_font(max(16, int(round(46 * scale))), active_hook.get("font_style", "bold"))
            hk_txt = str(active_hook["text"])
            accent = str(active_hook.get("accent_match", ""))
            spans = (
                _tokenize_highlights(hk_txt, [{"match": accent, "color": "#FFD166"}], "#FFFFFF")
                if accent
                else [(hk_txt, "#FFFFFF")]
            )
            stroke_w = max(2, int(round(4 * scale)))
            _draw_styled_line(draw, w * 0.5, int(round(134 * scale)), spans, font_hk, stroke_w, alpha)

    # 5. Bottom-safe Chinese subtitles (~78-84% height, dark gradient underneath)
    if active_sub:
        st0, st1 = active_sub["t"], active_sub["e"]
        alpha = int(round(255 * min(_clamp((t - st0) / 0.06, 0.0, 1.0), _clamp((st1 - t) / 0.06, 0.0, 1.0))))
        if alpha > 4:
            font_sz = max(18, int(round(56 * scale)))
            font_sub = _load_font(font_sz, "bold")
            stroke_w = max(2, int(round(5 * scale)))
            max_line_w = int(round(w * 0.86))
            wrapped_lines: list[str] = []
            for raw_line in active_sub["lines"]:
                wrapped_lines.extend(_wrap_text(draw, raw_line, font_sub, max_line_w))
            line_h = int(round(font_sz * 1.28))
            total_h = len(wrapped_lines) * line_h
            base_y = int(round(h * 0.805 - total_h * 0.5))
            for idx, ln in enumerate(wrapped_lines):
                spans = _tokenize_highlights(ln, active_sub.get("highlights") or [], "#FFFFFF")
                _draw_styled_line(draw, w * 0.5, base_y + idx * line_h, spans, font_sub, stroke_w, alpha)

    return np.asarray(ov, dtype=np.uint8)


def _render_shot_frame(
    shot: dict[str, Any],
    plates_cache: dict[Path, Image.Image],
    t_local: float,
    t_global: float,
    shot_dur: float,
    w: int,
    h: int,
    scrim_keep: np.ndarray,
    scrim_add: np.ndarray,
    grain_sheet: np.ndarray,
    frame_idx: int,
    subtitles: list[dict[str, Any]],
    badges: list[dict[str, Any]],
    hook_title: dict[str, Any] | None,
    watermark: dict[str, Any] | None,
    progress_bar: bool,
    total_dur: float,
) -> np.ndarray:
    u = _clamp(t_local / max(1e-6, shot_dur), 0.0, 1.0)
    cam = shot.get("camera") or {}
    z0 = float(cam.get("z0", 1.02))
    z1 = float(cam.get("z1", 1.10))
    pan_x = float(cam.get("pan_x", 0.0)) * (w / 1080.0)
    pan_y = float(cam.get("pan_y", 0.0)) * (h / 1920.0)
    breathe_px = float(cam.get("breathe_px", 4.0)) * (w / 1080.0)
    ease = _smoothstep(u)
    zoom = z0 + (z1 - z0) * ease
    cur_pan_x = pan_x * (ease - 0.5)
    cur_pan_y = pan_y * (ease - 0.5)

    start_p = _resolve_path(shot["start_plate"])
    end_p = _resolve_path(shot.get("end_plate") or shot["start_plate"])
    switch_at = shot.get("switch_at")
    trans = str(shot.get("transition", "pose_dissolve"))
    trans_dur = float(shot.get("transition_dur", 0.18))
    flash_amt = float(shot.get("flash", 0.0))

    if switch_at is None or start_p == end_p:
        base = _camera_crop_arr(plates_cache[start_p], w, h, zoom, cur_pan_x, cur_pan_y, breathe_px, t_global)
    else:
        sw_local = float(switch_at) - float(shot["start"])
        half = trans_dur * 0.5
        if t_local <= sw_local - half:
            base = _camera_crop_arr(plates_cache[start_p], w, h, zoom, cur_pan_x, cur_pan_y, breathe_px, t_global)
        elif t_local >= sw_local + half:
            # Optional gentle zoom bump post-reveal for pullback_whip
            z_b = zoom * (0.985 if trans == "pullback_whip" else 1.0)
            base = _camera_crop_arr(plates_cache[end_p], w, h, max(1.0, z_b), cur_pan_x, cur_pan_y, breathe_px, t_global)
        else:
            alpha = _smoothstep((t_local - (sw_local - half)) / max(1e-6, trans_dur))
            if trans == "pullback_whip":
                kick = math.sin(math.pi * alpha)
                z_a = zoom + 0.05 * kick
                z_b = max(1.0, zoom - 0.04 * (1.0 - alpha))
                whip_y = 95.0 * (h / 1920.0) * (alpha - 0.5)
                arr_a = _camera_crop_arr(
                    plates_cache[start_p], w, h, z_a, cur_pan_x, cur_pan_y - whip_y, breathe_px, t_global
                )
                arr_b = _camera_crop_arr(
                    plates_cache[end_p], w, h, z_b, cur_pan_x, cur_pan_y + whip_y * 0.6, breathe_px, t_global
                )
                # Fast sharp whip transition without lingering double-exposure
                mask_s = _smoothstep((alpha - 0.15) / 0.70)
                wipe_y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
                mask = _clamp_arr((mask_s * 2.2 - wipe_y * 1.2), 0.0, 1.0)
                blended = arr_a.astype(np.float32) * (1.0 - mask) + arr_b.astype(np.float32) * mask
                shutter = 1.0 - 0.22 * kick
                base = np.clip(blended * shutter, 0, 255).astype(np.uint8)
            else:
                arr_a = _camera_crop_arr(plates_cache[start_p], w, h, zoom, cur_pan_x, cur_pan_y, breathe_px, t_global)
                arr_b = _camera_crop_arr(plates_cache[end_p], w, h, zoom, cur_pan_x, cur_pan_y, breathe_px, t_global)
                blended = arr_a.astype(np.float32) * (1.0 - alpha) + arr_b.astype(np.float32) * alpha
                if flash_amt > 0.0:
                    bloom = 255.0 * flash_amt * math.sin(math.pi * alpha)
                    blended = blended + bloom
                base = np.clip(blended, 0, 255).astype(np.uint8)

    # Scrim darkening + organic animated 35mm grain
    work = base.astype(np.float32) * scrim_keep + scrim_add
    pad = grain_sheet.shape[0] - h
    ox = (frame_idx * 17 + 7) % pad
    oy = (frame_idx * 29 + 13) % pad
    grain = grain_sheet[oy : oy + h, ox : ox + w, None]
    work = np.clip(work + grain, 0.0, 255.0)

    # Alpha composite HUD & subtitles
    ov = _render_hud_and_subtitles(
        w, h, t_global, total_dur, subtitles, badges, hook_title, watermark, progress_bar
    )
    if ov is not None:
        a = (ov[..., 3:4].astype(np.float32)) / 255.0
        work = work * (1.0 - a) + ov[..., :3].astype(np.float32) * a

    return np.clip(work, 0, 255).astype(np.uint8)


def _clamp_arr(arr: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return np.clip(arr, lo, hi)


def _decode_audio_f32(path: Path, sr: int = AUDIO_SR, ss: float | None = None, dur: float | None = None) -> np.ndarray:
    cmd = [FF, "-hide_banner", "-loglevel", "error"]
    if ss is not None and ss > 0:
        cmd.extend(["-ss", f"{ss:.4f}"])
    if dur is not None and dur > 0:
        cmd.extend(["-t", f"{dur:.4f}"])
    cmd.extend(["-i", str(path), "-vn", "-acodec", "pcm_f32le", "-ar", str(sr), "-ac", "2", "-f", "f32le", "pipe:1"])
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError(f"FFmpeg audio decode failed for {path}: {res.stderr.decode('utf-8', 'ignore')}")
    buf = np.frombuffer(res.stdout, dtype=np.float32)
    n_samples = (len(buf) // 2) * 2
    return buf[:n_samples].reshape(-1, 2).copy()


def _synth_b3_ambience(n_samples: int, sr: int, start_s: float, end_s: float, fade_in: float, fade_out: float, gain: float) -> np.ndarray:
    out = np.zeros((n_samples, 2), dtype=np.float32)
    i0 = max(0, int(round(start_s * sr)))
    i1 = min(n_samples, int(round(end_s * sr)))
    if i1 <= i0:
        return out
    m = i1 - i0
    t = np.arange(m, dtype=np.float32) / sr

    # Subterranean fluorescent ballast hum (50Hz + 100Hz + 150Hz) with tiny beat shimmer
    hum = (
        0.50 * np.sin(2.0 * np.pi * 50.0 * t)
        + 0.34 * np.sin(2.0 * np.pi * 100.0 * t + 0.4)
        + 0.16 * np.sin(2.0 * np.pi * 150.0 * t + 0.9)
    )
    hum *= (0.90 + 0.10 * np.sin(2.0 * np.pi * 0.75 * t))

    # Band-limited dark HVAC air rumble via rolling mean of Gaussian noise
    rng = np.random.default_rng(1003)
    white_l = rng.normal(0.0, 1.0, size=m).astype(np.float32)
    white_r = rng.normal(0.0, 1.0, size=m).astype(np.float32)
    k = np.ones(140, dtype=np.float32) / 140.0
    air_l = np.convolve(white_l, k, mode="same")
    air_r = np.convolve(white_r, k, mode="same")
    air_l = air_l / (np.max(np.abs(air_l)) + 1e-6)
    air_r = air_r / (np.max(np.abs(air_r)) + 1e-6)

    env = np.ones(m, dtype=np.float32)
    fi = min(m, int(round(fade_in * sr)))
    fo = min(m, int(round(fade_out * sr)))
    if fi > 0:
        env[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32) ** 1.5
    if fo > 0:
        env[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32) ** 1.5

    bed_l = (0.35 * hum + 0.65 * air_l) * env * gain
    bed_r = (0.35 * hum + 0.65 * air_r) * env * gain
    out[i0:i1, 0] = bed_l
    out[i0:i1, 1] = bed_r
    return out


def _synth_foley_cue(cue_type: str, sr: int, gain: float) -> np.ndarray:
    rng = np.random.default_rng(abs(hash(cue_type)) % (2**31))
    if cue_type == "match_snap":
        dur = 0.16
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        click = rng.normal(0.0, 1.0, m).astype(np.float32) * np.exp(-t * 85.0)
        thump = np.sin(2.0 * np.pi * (170.0 * np.exp(-t * 22.0) + 55.0) * t) * np.exp(-t * 26.0)
        sig = (0.52 * click + 0.65 * thump) * gain
        return np.stack([sig, sig * 0.96], axis=1)

    if cue_type == "shutter_whoosh":
        dur = 0.28
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        noise = rng.normal(0.0, 1.0, m).astype(np.float32)
        k = np.ones(18, dtype=np.float32) / 18.0
        air = np.convolve(noise, k, mode="same")
        air /= np.max(np.abs(air)) + 1e-6
        env = np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.4
        leaf = np.sin(2.0 * np.pi * 680.0 * t) * np.exp(-t * 70.0) * 0.28
        sig = (air * env * 0.85 + leaf) * gain
        pan = np.linspace(0.85, 1.15, m, dtype=np.float32)
        return np.stack([sig * pan, sig * (2.0 - pan)], axis=1)

    if cue_type == "ui_tick":
        dur = 0.09
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        tone = (
            0.7 * np.sin(2.0 * np.pi * 1180.0 * t) + 0.3 * np.sin(2.0 * np.pi * 2360.0 * t)
        ) * np.exp(-t * 55.0)
        sig = tone * gain
        return np.stack([sig, sig], axis=1)

    if cue_type == "hall_swell":
        dur = 0.56
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        sub = np.sin(2.0 * np.pi * (46.0 + 38.0 * np.sin(np.pi * t / dur)) * t)
        noise = rng.normal(0.0, 1.0, m).astype(np.float32)
        k = np.ones(64, dtype=np.float32) / 64.0
        room = np.convolve(noise, k, mode="same")
        room /= np.max(np.abs(room)) + 1e-6
        env = (np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.6)
        sig = (0.55 * sub + 0.50 * room) * env * gain
        return np.stack([sig * 0.94, sig * 1.04], axis=1)

    if cue_type == "rig_click_chime":
        dur = 0.28
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        snap = rng.normal(0.0, 1.0, m).astype(np.float32) * np.exp(-t * 95.0)
        latch = np.sin(2.0 * np.pi * 420.0 * t) * np.exp(-t * 32.0)
        chirp = np.sin(2.0 * np.pi * 1480.0 * np.maximum(0.0, t - 0.045)) * np.exp(-np.maximum(0.0, t - 0.045) * 35.0)
        chirp[t < 0.045] = 0.0
        sig = (0.45 * snap + 0.45 * latch + 0.32 * chirp) * gain
        return np.stack([sig * 1.03, sig * 0.95], axis=1)

    # Default subtle percussive pulse
    dur = 0.14
    m = int(sr * dur)
    t = np.arange(m, dtype=np.float32) / sr
    sig = np.sin(2.0 * np.pi * 220.0 * t) * np.exp(-t * 30.0) * gain
    return np.stack([sig, sig], axis=1)


def _write_wav_i16(path: Path, data: np.ndarray, sr: int = AUDIO_SR) -> None:
    clipped = np.clip(data, -0.999, 0.999)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _mix_and_loudnorm_audio(
    plan: dict[str, Any],
    timeline_data: list[dict[str, Any]],
    total_dur: float,
    tmp_dir: Path,
) -> tuple[Path, dict[str, Any]]:
    sr = AUDIO_SR
    n_samples = int(round(total_dur * sr))
    voice = np.zeros((n_samples, 2), dtype=np.float32)

    audio_cfg = plan.get("audio") or {}
    voice_gain = float(audio_cfg.get("voice_gain", 1.0))

    # Load whole-track voice or segment files cleanly within [0, total_dur]
    first_meta = timeline_data[0] if timeline_data else {}
    whole_mode = first_meta.get("mode") == "whole"
    whole_path = _resolve_path(first_meta.get("file", "")) if whole_mode and first_meta.get("file") else None

    for beat in timeline_data:
        b_s = float(beat.get("s", 0.0))
        b_e = float(beat.get("e", b_s))
        if b_s >= total_dur:
            continue
        if whole_mode and whole_path and whole_path.exists():
            seg = _decode_audio_f32(whole_path, sr=sr, ss=b_s, dur=max(0.05, min(b_e, total_dur) - b_s))
            dst_i = max(0, int(round(b_s * sr)))
        else:
            rel_f = beat.get("file")
            if not rel_f:
                continue
            fpath = _resolve_path(rel_f)
            if not fpath.exists():
                continue
            seg = _decode_audio_f32(fpath, sr=sr)
            base_t = float(beat.get("base", b_s))
            dst_i = max(0, int(round(base_t * sr)))

        avail = n_samples - dst_i
        if avail <= 0 or len(seg) == 0:
            continue
        take = min(avail, len(seg))
        voice[dst_i : dst_i + take] += seg[:take] * voice_gain

    # Compute smooth voice activity envelope for subtle ambience ducking (~0.55x when speaking)
    mono_abs = np.max(np.abs(voice), axis=1)
    env_win = int(sr * 0.08)
    kernel = np.ones(env_win, dtype=np.float32) / env_win
    speech_env = np.convolve(mono_abs, kernel, mode="same")
    duck = np.where(speech_env > 0.015, 0.56, 1.0).astype(np.float32)[:, None]

    bed_mix = np.zeros((n_samples, 2), dtype=np.float32)
    for amb in audio_cfg.get("ambience") or []:
        bed_mix += _synth_b3_ambience(
            n_samples,
            sr,
            float(amb.get("start", 0.0)),
            min(total_dur, float(amb.get("end", total_dur))),
            float(amb.get("fade_in", 0.5)),
            float(amb.get("fade_out", 0.5)),
            float(amb.get("gain", 0.045)),
        )
    bed_mix *= duck

    sfx_mix = np.zeros((n_samples, 2), dtype=np.float32)
    for cue in audio_cfg.get("sfx") or []:
        t_cue = float(cue.get("t", 0.0))
        if t_cue >= total_dur:
            continue
        wave_cue = _synth_foley_cue(str(cue.get("type", "match_snap")), sr, float(cue.get("gain", 0.18)))
        i0 = max(0, int(round(t_cue * sr)))
        take = min(len(wave_cue), n_samples - i0)
        if take > 0:
            sfx_mix[i0 : i0 + take] += wave_cue[:take]

    # Optional explicit audio cuts
    mix = voice + bed_mix + sfx_mix
    for cut in audio_cfg.get("audio_cuts") or []:
        c0 = max(0, int(round(float(cut["start"]) * sr)))
        c1 = min(n_samples, int(round(float(cut["end"]) * sr)))
        if c1 > c0:
            mix[c0:c1] *= float(cut.get("gain", 0.0))

    # Tail fade out (0.35s)
    tail_n = min(n_samples, int(round(float(audio_cfg.get("tail_fade", 0.35)) * sr)))
    if tail_n > 0:
        mix[-tail_n:] *= np.linspace(1.0, 0.0, tail_n, dtype=np.float32)[:, None]

    raw_wav = tmp_dir / "mix_raw.wav"
    norm_wav = tmp_dir / "mix_loudnorm.wav"
    _write_wav_i16(raw_wav, mix, sr=sr)

    # Pass 1 loudnorm measurement (TP=-2.0 leaves headroom for AAC encoding)
    p1 = subprocess.run(
        [
            FF, "-hide_banner", "-y", "-i", str(raw_wav),
            "-af", "loudnorm=I=-14:TP=-2.0:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    )
    m_json = re.search(r"\{\s*\"input_i\".*?\}", p1.stderr, re.S)
    loud_stats: dict[str, Any] = {}
    af_pass2 = "loudnorm=I=-14:TP=-2.0:LRA=11,alimiter=limit=0.80"
    if m_json:
        try:
            loud_stats = json.loads(m_json.group(0))
            af_pass2 = (
                f"loudnorm=I=-14:TP=-2.0:LRA=11:"
                f"measured_I={loud_stats['input_i']}:measured_TP={loud_stats['input_tp']}:"
                f"measured_LRA={loud_stats['input_lra']}:measured_thresh={loud_stats['input_thresh']}:"
                f"offset={loud_stats['target_offset']}:linear=true,"
                f"alimiter=limit=0.80"
            )
        except Exception:
            pass

    p2 = subprocess.run(
        [
            FF, "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw_wav),
            "-af", af_pass2, "-ar", str(sr), "-ac", "2", str(norm_wav),
        ],
        capture_output=True,
        text=True,
    )
    if p2.returncode != 0:
        raise RuntimeError(f"FFmpeg loudnorm pass 2 failed: {p2.stderr}")

    return norm_wav, loud_stats


def _build_audit_grid(mp4_path: Path, out_jpg: Path, stamps: list[tuple[float, str]]) -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="plate_audit_"))
    try:
        cols, rows = 3, 3
        cell_w, cell_h = 420, 746
        bar_h = 34
        pad = 16
        header_h = 56
        sheet_w = cols * cell_w + (cols + 1) * pad
        sheet_h = header_h + rows * (cell_h + bar_h) + (rows + 1) * pad
        sheet = Image.new("RGB", (sheet_w, sheet_h), (16, 18, 22))
        draw = ImageDraw.Draw(sheet)
        font_hdr = _load_font(22, "bold")
        font_lbl = _load_font(18, "bold")
        draw.text((pad, 14), f"State-Plate B-Mode Audit ({mp4_path.name})", font=font_hdr, fill=(240, 244, 248))

        for idx, (ts, label) in enumerate(stamps[:9]):
            frame_png = tmp_dir / f"f_{idx:02d}.png"
            subprocess.run(
                [FF, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{ts:.3f}", "-i", str(mp4_path), "-frames:v", "1", str(frame_png)],
                check=True,
            )
            with Image.open(frame_png) as fim:
                tile = fim.convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
            r = idx // cols
            c = idx % cols
            x = pad + c * (cell_w + pad)
            y = header_h + pad + r * (cell_h + bar_h + pad)
            # Label strip ABOVE the frame so rendered HUD badges inside the frame stay 100% visible
            draw.rounded_rectangle([x, y, x + cell_w, y + bar_h - 4], radius=8, fill=(28, 31, 38))
            tag = f"{ts:05.2f}s · {label}"
            draw.text((x + 12, y + 5), tag, font=font_lbl, fill=(255, 209, 102))
            sheet.paste(tile, (x, y + bar_h))

        out_jpg.parent.mkdir(parents=True, exist_ok=True)
        _save_under_limit(sheet, out_jpg, 1_400_000)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def run_engine(args: argparse.Namespace) -> None:
    t0 = time.perf_counter()
    plan_path = _resolve_path(args.plan)
    plan_dir = plan_path.parent
    plan = json.loads(plan_path.read_text(encoding="utf-8"))

    fps = int(plan.get("fps", 30))
    scale = float(args.draft_scale)
    w = _even(int(round(int(plan.get("width", 1080)) * scale)))
    h = _even(int(round(int(plan.get("height", 1920)) * scale)))
    total_dur = float(args.seconds) if args.seconds is not None else float(plan["duration"])
    total_frames = int(round(total_dur * fps))

    timeline_path = _resolve_path(plan.get("timeline", "tts/timeline.json"))
    timeline_data = json.loads(timeline_path.read_text(encoding="utf-8"))
    subtitles = _flatten_subtitles(timeline_data, plan.get("highlights") or [])

    badges = plan.get("badges") or []
    hook_title = plan.get("hook_title")
    watermark = plan.get("watermark")
    progress_bar = bool(plan.get("progress_bar", True))
    grain_amp = float(plan.get("grain_amp", 2.8))

    out_path = _resolve_path(args.out or plan.get("out") or "film/out/preview.mp4")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cache_dir = _resolve_path(plan.get("cache_dir", "film/out/plate_cache"))
    cache_dir.mkdir(parents=True, exist_ok=True)

    # Trim shots to total_dur cleanly and compute exact integer frame ranges without gaps
    shots_raw = [s for s in plan["shots"] if float(s["start"]) < total_dur]
    shot_jobs: list[tuple[dict[str, Any], int, int]] = []
    for idx, sh in enumerate(shots_raw):
        f0 = int(round(float(sh["start"]) * fps))
        f1 = total_frames if idx == len(shots_raw) - 1 else min(total_frames, int(round(float(sh["end"]) * fps)))
        if f1 > f0:
            shot_jobs.append((sh, f0, f1))

    scrim_keep, scrim_add = _build_scrim_overlay(w, h)
    grain_sheet = _build_grain_sheet(w, h, grain_amp)
    plates_cache: dict[Path, Image.Image] = {}

    shot_mp4s: list[Path] = []
    cache_hits = 0

    for sh, f0, f1 in shot_jobs:
        n_frames = f1 - f0
        t_s0 = f0 / fps
        t_s1 = f1 / fps

        # Collect dependencies for content-addressed key
        plate_paths = [_resolve_path(sh["start_plate"], plan_dir)]
        if sh.get("end_plate"):
            ep = _resolve_path(sh["end_plate"], plan_dir)
            if ep != plate_paths[0]:
                plate_paths.append(ep)
        plate_sigs = [_file_sig(p) for p in plate_paths]

        rel_subs = [s for s in subtitles if s["e"] > t_s0 and s["t"] < t_s1]
        rel_badges = [b for b in badges if float(b["end"]) > t_s0 and float(b["start"]) < t_s1]
        rel_hook = (
            hook_title
            if (hook_title and float(hook_title.get("end", 0.0)) > t_s0 and float(hook_title.get("start", 0.0)) < t_s1)
            else None
        )

        key_payload = {
            "v": ENGINE_VERSION,
            "w": w,
            "h": h,
            "fps": fps,
            "f0": f0,
            "f1": f1,
            "total_dur": total_dur,
            "shot": sh,
            "plates": plate_sigs,
            "subs": rel_subs,
            "badges": rel_badges,
            "hook": rel_hook,
            "watermark": watermark,
            "progress_bar": progress_bar,
            "grain_amp": grain_amp,
        }
        sha = hashlib.sha256(json.dumps(key_payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
        shot_mp4 = cache_dir / f"{sh['id']}_{sha}.mp4"

        hit = False
        if not args.no_cache and shot_mp4.exists():
            info = _ffprobe_video_info(shot_mp4)
            if info.get("width") == w and info.get("height") == h and info.get("frames") == n_frames:
                hit = True
                cache_hits += 1

        if not hit:
            # Determine overscan factor from max zoom + transition kick
            max_z = max(float((sh.get("camera") or {}).get("z0", 1.02)), float((sh.get("camera") or {}).get("z1", 1.10)))
            os_factor = max(1.22, max_z * 1.12 + 0.08)
            for p in plate_paths:
                if p not in plates_cache:
                    plates_cache[p] = _prepare_overscan_plate(p, w, h, os_factor)

            tmp_mp4 = shot_mp4.with_suffix(".tmp.mp4")
            ff_cmd = [
                FF, "-hide_banner", "-loglevel", "error", "-y",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "pipe:0",
                "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p", "-an",
                str(tmp_mp4),
            ]
            proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
            assert proc.stdin is not None
            try:
                shot_dur = t_s1 - t_s0
                for g_f in range(f0, f1):
                    t_g = g_f / fps
                    t_loc = t_g - float(sh["start"])
                    frame = _render_shot_frame(
                        sh, plates_cache, t_loc, t_g, shot_dur, w, h,
                        scrim_keep, scrim_add, grain_sheet, g_f,
                        rel_subs, rel_badges, rel_hook, watermark, progress_bar, total_dur,
                    )
                    proc.stdin.write(frame.tobytes())
                proc.stdin.close()
                rc = proc.wait()
                if rc != 0:
                    err = proc.stderr.read().decode("utf-8", "ignore") if proc.stderr else ""
                    raise RuntimeError(f"FFmpeg shot encode failed ({sh['id']}): {err}")
                os.replace(tmp_mp4, shot_mp4)
            finally:
                if tmp_mp4.exists():
                    tmp_mp4.unlink(missing_ok=True)

        shot_mp4s.append(shot_mp4)

    # Concat silent shots + mix/loudnorm audio + mux final MP4
    tmp_dir = Path(tempfile.mkdtemp(prefix="plate_mix_"))
    try:
        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in shot_mp4s) + "\n", encoding="utf-8")
        silent_mp4 = tmp_dir / "silent.mp4"
        subprocess.run(
            [FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(silent_mp4)],
            check=True,
        )

        audio_wav, loud_stats = _mix_and_loudnorm_audio(plan, timeline_data, total_dur, tmp_dir)

        tmp_out = out_path.with_suffix(".tmp.mp4")
        subprocess.run(
            [
                FF, "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(silent_mp4), "-i", str(audio_wav),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(AUDIO_SR),
                "-shortest", "-movflags", "+faststart",
                str(tmp_out),
            ],
            check=True,
        )
        os.replace(tmp_out, out_path)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    elapsed = time.perf_counter() - t0
    print(
        f"RENDER_OK out={out_path} res={w}x{h} fps={fps} frames={total_frames} dur={total_dur:.2f}s "
        f"shots={len(shot_jobs)} cache_hits={cache_hits}/{len(shot_jobs)} elapsed={elapsed:.2f}s"
    )
    if loud_stats:
        print(
            f"LOUDNORM_INPUT I={loud_stats.get('input_i')} TP={loud_stats.get('input_tp')} "
            f"LRA={loud_stats.get('input_lra')} target=-14.0LUFS"
        )

    if args.audit_grid:
        stamps = plan.get("audit_stamps")
        if not stamps:
            stamps = [(round((i + 0.5) * total_dur / 9.0, 2), f"f{i+1}") for i in range(9)]
        else:
            stamps = [(float(s["t"]), str(s.get("label", f"{s['t']}s"))) for s in stamps]
        audit_path = _resolve_path(args.audit_grid)
        _build_audit_grid(out_path, audit_path, stamps)
        print(f"AUDIT_GRID out={audit_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description="B-mode State-Plate documentary video engine")
    ap.add_argument("plan", help="Path to declarative plate_plan.json")
    ap.add_argument("--out", help="Output MP4 path (overrides plan.out)")
    ap.add_argument("--audit-grid", help="Output 3x3 audit JPG path")
    ap.add_argument("--draft-scale", type=float, default=1.0, help="Resolution multiplier (e.g. 0.5 for fast preview)")
    ap.add_argument("--no-cache", action="store_true", help="Force re-render all shot caches")
    ap.add_argument("--seconds", type=float, default=None, help="Optional max duration override in seconds")
    args = ap.parse_args()
    run_engine(args)


if __name__ == "__main__":
    main()
