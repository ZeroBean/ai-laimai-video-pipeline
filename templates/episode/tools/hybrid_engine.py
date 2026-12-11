#!/usr/bin/env python3
"""Route 1 Hybrid Documentary Video Engine.

Composites real Veo/MP4 live-action clips, deterministic Playwright Chromium
HTML5/CSS3/SVG motion-graphic scenes, and transparent AR/telemetry overlays
at 1080x1920 @ 30fps with content-addressed per-segment caching, tight
documentary transitions, synced Foley SFX + -14 LUFS two-pass loudnorm,
and transition/segment audit contact sheets.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from cfg import CHROME, FF, FP, ROOT  # noqa: E402
from grid import _save_under_limit  # noqa: E402
from plate_engine import (  # noqa: E402
    AUDIO_SR,
    _build_audit_grid,
    _build_grain_sheet,
    _build_scrim_overlay,
    _clamp,
    _decode_audio_f32,
    _even,
    _ffprobe_video_info,
    _file_sig,
    _flatten_subtitles,
    _load_font,
    _render_hud_and_subtitles,
    _resolve_path,
    _smoothstep,
    _synth_b3_ambience,
    _synth_foley_cue,
    _write_wav_i16,
)

ENGINE_VERSION = "hybrid-v1.0"


def _synth_hybrid_foley(cue_type: str, sr: int, gain: float) -> np.ndarray:
    if cue_type in {"match_snap", "shutter_whoosh", "ui_tick", "hall_swell"}:
        return _synth_foley_cue(cue_type, sr, gain)

    rng = np.random.default_rng(abs(hash(cue_type)) % (2**31))

    if cue_type == "servo_whir":
        dur = 0.72
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        freq = 185.0 + 75.0 * np.sin(np.pi * t / dur)
        phase = np.cumsum(2.0 * np.pi * freq / sr)
        tone = 0.55 * np.sin(phase) + 0.25 * np.sin(2.0 * phase)
        air = np.convolve(rng.normal(0.0, 1.0, m).astype(np.float32), np.ones(24, np.float32) / 24.0, mode="same")
        air /= np.max(np.abs(air)) + 1e-6
        env = np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.15
        sig = (0.65 * tone + 0.35 * air) * env * gain
        return np.stack([sig * 0.96, sig * 1.04], axis=1)

    if cue_type == "key_typing":
        dur = 0.96
        m = int(sr * dur)
        out = np.zeros((m, 2), dtype=np.float32)
        clicks = [0.02, 0.09, 0.14, 0.21, 0.27, 0.33, 0.40, 0.45, 0.52, 0.58, 0.65, 0.72, 0.78, 0.85, 0.90]
        for idx, ct in enumerate(clicks):
            i0 = int(ct * sr)
            cm = min(int(sr * 0.032), m - i0)
            if cm <= 0:
                continue
            t = np.arange(cm, dtype=np.float32) / sr
            body = np.sin(2.0 * np.pi * (420.0 + (idx % 4) * 55.0) * t) * np.exp(-t * 140.0)
            snap = rng.normal(0.0, 1.0, cm).astype(np.float32) * np.exp(-t * 210.0)
            amp = (0.72 + 0.28 * ((idx % 3) / 2.0)) * gain
            pan = 0.75 + 0.50 * (idx / max(1, len(clicks) - 1))
            sig = (0.48 * body + 0.52 * snap) * amp
            out[i0 : i0 + cm, 0] += sig * (1.2 - 0.35 * pan)
            out[i0 : i0 + cm, 1] += sig * (0.85 + 0.35 * pan)
        return out

    if cue_type == "stamp_slam":
        dur = 0.36
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        sub = np.sin(2.0 * np.pi * (125.0 * np.exp(-t * 18.0) + 42.0) * t) * np.exp(-t * 14.0)
        crack = rng.normal(0.0, 1.0, m).astype(np.float32) * np.exp(-t * 95.0)
        sig = (0.75 * sub + 0.45 * crack) * gain
        return np.stack([sig, sig * 0.97], axis=1)

    if cue_type == "data_tick_burst":
        dur = 0.72
        m = int(sr * dur)
        out = np.zeros((m, 2), dtype=np.float32)
        times = [0.00, 0.05, 0.10, 0.16, 0.22, 0.29, 0.37, 0.46, 0.56, 0.68]
        for idx, ct in enumerate(times):
            i0 = int(ct * sr)
            cm = min(int(sr * 0.045), m - i0)
            if cm <= 0:
                continue
            t = np.arange(cm, dtype=np.float32) / sr
            freq = 920.0 + idx * 58.0
            tick = (0.75 * np.sin(2.0 * np.pi * freq * t) + 0.25 * np.sin(4.0 * np.pi * freq * t)) * np.exp(-t * 85.0)
            amp = (0.55 + 0.45 * (idx / max(1, len(times) - 1))) * gain
            out[i0 : i0 + cm, 0] += tick * amp * 0.96
            out[i0 : i0 + cm, 1] += tick * amp * 1.04
        return out

    if cue_type == "rig_click_chime":
        dur = 0.34
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        clasp = rng.normal(0.0, 1.0, m).astype(np.float32) * np.exp(-t * 110.0)
        latch = np.sin(2.0 * np.pi * 380.0 * t) * np.exp(-t * 36.0)
        beep1 = np.sin(2.0 * np.pi * 1046.0 * np.maximum(0.0, t - 0.06)) * np.exp(-np.maximum(0.0, t - 0.06) * 42.0)
        beep1[t < 0.06] = 0.0
        beep2 = np.sin(2.0 * np.pi * 1318.0 * np.maximum(0.0, t - 0.14)) * np.exp(-np.maximum(0.0, t - 0.14) * 38.0)
        beep2[t < 0.14] = 0.0
        sig = (0.42 * clasp + 0.38 * latch + 0.28 * beep1 + 0.32 * beep2) * gain
        return np.stack([sig * 1.02, sig * 0.98], axis=1)

    if cue_type == "ar_lock":
        dur = 0.26
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        p1 = np.sin(2.0 * np.pi * 740.0 * t) * np.exp(-t * 36.0)
        p2 = np.sin(2.0 * np.pi * 1480.0 * np.maximum(0.0, t - 0.055)) * np.exp(-np.maximum(0.0, t - 0.055) * 28.0)
        p2[t < 0.055] = 0.0
        sig = (0.48 * p1 + 0.56 * p2) * gain
        return np.stack([sig * 0.95, sig * 1.05], axis=1)

    if cue_type == "cinema_boom":
        dur = 0.68
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        sub = np.sin(2.0 * np.pi * (82.0 * np.exp(-t * 5.0) + 34.0) * t) * np.exp(-t * 4.2)
        shimmer = (
            0.5 * np.sin(2.0 * np.pi * 523.0 * t) + 0.35 * np.sin(2.0 * np.pi * 784.0 * t)
        ) * (np.sin(np.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.3) * 0.24
        sig = (0.78 * sub + shimmer) * gain
        return np.stack([sig, sig * 0.98], axis=1)

    if cue_type == "glitch_tear":
        dur = 0.24
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        sweep = np.sin(2.0 * np.pi * (920.0 * np.exp(-t * 14.0) + 85.0) * t) * np.exp(-t * 9.0)
        crackle = rng.normal(0.0, 1.0, m).astype(np.float32)
        crackle *= (rng.random(m) > 0.68).astype(np.float32) * np.exp(-t * 10.0)
        sig = (0.58 * sweep + 0.52 * crackle) * gain
        return np.stack([sig * 1.04, sig * 0.94], axis=1)

    if cue_type == "flash_hit":
        dur = 0.14
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        snap = rng.normal(0.0, 1.0, m).astype(np.float32) * np.exp(-t * 68.0)
        punch = np.sin(2.0 * np.pi * (150.0 * np.exp(-t * 24.0) + 52.0) * t) * np.exp(-t * 22.0)
        sig = (0.48 * snap + 0.68 * punch) * gain
        return np.stack([sig, sig * 0.97], axis=1)

    if cue_type == "beep_chorus":
        dur = 4.20
        m = int(sr * dur)
        out = np.zeros((m, 2), dtype=np.float32)
        freqs = (880.0, 1046.5, 1174.6, 1318.5)
        t_cur = 0.08
        idx = 0
        while t_cur < dur - 0.10:
            i0 = int(t_cur * sr)
            cm = min(int(sr * 0.055), m - i0)
            if cm > 0:
                t = np.arange(cm, dtype=np.float32) / sr
                f = freqs[idx % len(freqs)]
                tone = np.sin(2.0 * np.pi * f * t) * np.exp(-t * 48.0)
                pan = 0.25 + 0.50 * ((idx * 37 % 10) / 9.0)
                amp = (0.55 + 0.45 * ((idx % 3) / 2.0)) * gain
                out[i0 : i0 + cm, 0] += tone * amp * (1.2 - 0.4 * pan)
                out[i0 : i0 + cm, 1] += tone * amp * (0.8 + 0.4 * pan)
            t_cur += 0.22 + (idx % 3) * 0.07
            idx += 1
        return out

    if cue_type == "alarm_buzz":
        dur = 1.15
        m = int(sr * dur)
        t = np.arange(m, dtype=np.float32) / sr
        gate = np.where((t < 0.42) | ((t >= 0.54) & (t < 1.02)), 1.0, 0.0).astype(np.float32)
        buzz = np.tanh(1.8 * (0.55 * np.sin(2.0 * np.pi * 440.0 * t) + 0.45 * np.sin(2.0 * np.pi * 587.0 * t)))
        sub = np.sin(2.0 * np.pi * 78.0 * t) * np.exp(-t * 5.0)
        sig = (0.62 * buzz * gate + 0.35 * sub) * np.exp(-np.maximum(0.0, t - 0.95) * 14.0) * gain
        return np.stack([sig * 0.98, sig * 1.02], axis=1)

    return _synth_foley_cue(cue_type, sr, gain)


def _mix_hybrid_audio(
    plan: dict[str, Any],
    timeline_data: list[dict[str, Any]],
    total_dur: float,
    tmp_dir: Path,
    time_offset: float = 0.0,
) -> tuple[Path, dict[str, Any]]:
    sr = AUDIO_SR
    n_samples = int(round(total_dur * sr))
    voice = np.zeros((n_samples, 2), dtype=np.float32)

    audio_cfg = plan.get("audio") or {}
    voice_gain = float(audio_cfg.get("voice_gain", 1.0))

    first_meta = timeline_data[0] if timeline_data else {}
    whole_mode = first_meta.get("mode") == "whole"
    whole_path = _resolve_path(first_meta.get("file", "")) if whole_mode and first_meta.get("file") else None

    for beat in timeline_data:
        raw_s = float(beat.get("s", 0.0))
        raw_e = float(beat.get("e", raw_s))
        b_s = raw_s - time_offset
        b_e = raw_e - time_offset
        if b_e <= 0.0 or b_s >= total_dur:
            continue
        if whole_mode and whole_path and whole_path.exists():
            clip_s = max(0.0, b_s)
            clip_e = min(b_e, total_dur)
            seg = _decode_audio_f32(whole_path, sr=sr, ss=clip_s + time_offset, dur=max(0.05, clip_e - clip_s))
            dst_i = max(0, int(round(clip_s * sr)))
        else:
            rel_f = beat.get("file")
            if not rel_f:
                continue
            fpath = _resolve_path(rel_f)
            if not fpath.exists():
                continue
            seg = _decode_audio_f32(fpath, sr=sr)
            base_t = float(beat.get("base", raw_s)) - time_offset
            if base_t < 0.0:
                head_skip = int(round(-base_t * sr))
                seg = seg[head_skip:] if head_skip < len(seg) else np.zeros((0, 2), dtype=np.float32)
                dst_i = 0
            else:
                dst_i = int(round(base_t * sr))

        avail = n_samples - dst_i
        if avail <= 0 or len(seg) == 0:
            continue
        take = min(avail, len(seg))
        voice[dst_i : dst_i + take] += seg[:take] * voice_gain

    mono_abs = np.max(np.abs(voice), axis=1)
    env_win = int(sr * 0.08)
    speech_env = np.convolve(mono_abs, np.ones(env_win, dtype=np.float32) / env_win, mode="same")
    duck = np.where(speech_env > 0.015, 0.54, 1.0).astype(np.float32)[:, None]

    bed_mix = np.zeros((n_samples, 2), dtype=np.float32)
    for amb in audio_cfg.get("ambience") or []:
        bed_mix += _synth_b3_ambience(
            n_samples,
            sr,
            float(amb.get("start", 0.0)),
            min(total_dur, float(amb.get("end", total_dur))),
            float(amb.get("fade_in", 0.5)),
            float(amb.get("fade_out", 0.5)),
            float(amb.get("gain", 0.042)),
        )
    bed_mix *= duck

    sfx_mix = np.zeros((n_samples, 2), dtype=np.float32)
    for cue in audio_cfg.get("sfx") or []:
        t_cue = float(cue.get("t", 0.0))
        if t_cue >= total_dur:
            continue
        wave_cue = _synth_hybrid_foley(str(cue.get("type", "match_snap")), sr, float(cue.get("gain", 0.18)))
        i0 = max(0, int(round(t_cue * sr)))
        take = min(len(wave_cue), n_samples - i0)
        if take > 0:
            sfx_mix[i0 : i0 + take] += wave_cue[:take]

    mix = voice + bed_mix + sfx_mix
    for cut in audio_cfg.get("audio_cuts") or []:
        c0 = max(0, int(round(float(cut["start"]) * sr)))
        c1 = min(n_samples, int(round(float(cut["end"]) * sr)))
        if c1 > c0:
            mix[c0:c1] *= float(cut.get("gain", 0.0))

    tail_n = min(n_samples, int(round(float(audio_cfg.get("tail_fade", 0.35)) * sr)))
    if tail_n > 0:
        mix[-tail_n:] *= np.linspace(1.0, 0.0, tail_n, dtype=np.float32)[:, None]

    raw_wav = tmp_dir / "mix_raw.wav"
    norm_wav = tmp_dir / "mix_loudnorm.wav"
    _write_wav_i16(raw_wav, mix, sr=sr)

    # Disable alimiter auto-leveling (level=0) so -14 LUFS loudness isn't pushed up to 0 dBFS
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
    af_pass2 = "loudnorm=I=-14:TP=-2.0:LRA=11,alimiter=limit=0.80:level=0"
    if m_json:
        try:
            loud_stats = json.loads(m_json.group(0))
            af_pass2 = (
                f"loudnorm=I=-14:TP=-2.0:LRA=11:"
                f"measured_I={loud_stats['input_i']}:measured_TP={loud_stats['input_tp']}:"
                f"measured_LRA={loud_stats['input_lra']}:measured_thresh={loud_stats['input_thresh']}:"
                f"offset={loud_stats['target_offset']}:linear=true,"
                f"alimiter=limit=0.80:level=0"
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


class _MotionBrowser:
    """Lazy-initialized persistent Playwright Chromium session supporting multiple HTML bundles."""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self._pw = None
        self._browser = None
        self._pages: dict[Path, Any] = {}

    def _get_page(self, html_path: Path) -> Any:
        key = html_path.resolve()
        if key in self._pages:
            return self._pages[key]
        if self._browser is None:
            from playwright.sync_api import sync_playwright

            self._pw = sync_playwright().start()
            launch_args = ["--no-sandbox", "--hide-scrollbars", "--allow-file-access-from-files"]
            try:
                self._browser = self._pw.chromium.launch(headless=True, args=launch_args)
            except Exception:
                self._browser = self._pw.chromium.launch(executable_path=CHROME, headless=True, args=launch_args)
        page = self._browser.new_page(viewport={"width": self.width, "height": self.height}, device_scale_factor=1)
        page.goto(key.as_uri(), wait_until="load", timeout=60000)
        page.wait_for_function("() => window.MOTION_READY === true", timeout=30000)
        self._pages[key] = page
        return page

    def render_frame(
        self, html_path: Path, scene: str, t_local: float, duration: float, params: dict[str, Any] | None, transparent: bool
    ) -> np.ndarray:
        page = self._get_page(html_path)
        page.evaluate(
            "([s, t, d, p]) => window.renderMotionFrame(s, t, d, p)",
            [scene, float(t_local), float(duration), params or {}],
        )
        png_bytes = page.screenshot(type="png", omit_background=transparent)
        with Image.open(io.BytesIO(png_bytes)) as im:
            mode = "RGBA" if transparent else "RGB"
            return np.asarray(im.convert(mode), dtype=np.uint8)

    def close(self) -> None:
        for page in self._pages.values():
            try:
                page.close()
            except Exception:
                pass
        self._pages.clear()
        if self._browser is not None:
            try:
                self._browser.close()
            except Exception:
                pass
            self._browser = None
        if self._pw is not None:
            try:
                self._pw.stop()
            except Exception:
                pass
            self._pw = None


def _stream_video_segment_frames(
    src_mp4: Path,
    trim_start: float,
    trim_end: float | None,
    speed: float,
    seg_dur: float,
    n_frames: int,
    fps: int,
    os_w: int,
    os_h: int,
    blur_radius: float,
    crop_y_bias: float = 0.5,
) -> list[np.ndarray]:
    if trim_end is not None and trim_end > trim_start:
        eff_speed = (trim_end - trim_start) / max(1e-6, seg_dur)
        read_dur = trim_end - trim_start + 0.15
    else:
        eff_speed = max(0.05, speed)
        read_dur = seg_dur * eff_speed + 0.15

    bias = _clamp(crop_y_bias, 0.0, 1.0)
    vf_parts = [
        f"setpts=(PTS-STARTPTS)/{eff_speed:.6f}",
        f"fps={fps}",
        f"scale={os_w}:{os_h}:force_original_aspect_ratio=increase",
        f"crop={os_w}:{os_h}:(iw-{os_w})/2:(ih-{os_h})*{bias:.3f}",
    ]
    if blur_radius > 0.0:
        vf_parts.append(f"gblur=sigma={blur_radius:.2f}:steps=2")

    cmd = [
        FF, "-hide_banner", "-loglevel", "error",
        "-ss", f"{max(0.0, trim_start):.4f}",
        "-t", f"{max(0.1, read_dur):.4f}",
        "-i", str(src_mp4),
        "-an",
        "-vf", ",".join(vf_parts),
        "-pix_fmt", "rgb24",
        "-f", "rawvideo",
        "pipe:1",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdout is not None
    frame_bytes = os_w * os_h * 3
    frames: list[np.ndarray] = []
    try:
        while len(frames) < n_frames:
            chunk = proc.stdout.read(frame_bytes)
            if not chunk or len(chunk) < frame_bytes:
                break
            arr = np.frombuffer(chunk, dtype=np.uint8).reshape((os_h, os_w, 3)).copy()
            frames.append(arr)
    finally:
        if proc.stdout:
            proc.stdout.close()
        proc.wait()

    if not frames:
        raise RuntimeError(f"Decoded 0 frames from video source: {src_mp4}")
    while len(frames) < n_frames:
        frames.append(frames[-1])
    return frames[:n_frames]


def _apply_micro_zoom(arr: np.ndarray, target_w: int, target_h: int, zoom: float) -> np.ndarray:
    os_h, os_w = arr.shape[:2]
    if os_w == target_w and os_h == target_h and zoom <= 1.001:
        return arr
    cw = max(2, min(os_w, int(round(os_w / max(1.0, zoom)))))
    ch = max(2, min(os_h, int(round(cw * (target_h / target_w)))))
    if ch > os_h:
        ch = os_h
        cw = max(2, min(os_w, int(round(ch * (target_w / target_h)))))
    x0 = (os_w - cw) // 2
    y0 = (os_h - ch) // 2
    cropped = arr[y0 : y0 + ch, x0 : x0 + cw]
    if cropped.shape[1] == target_w and cropped.shape[0] == target_h:
        return cropped
    im = Image.fromarray(cropped, mode="RGB").resize((target_w, target_h), Image.Resampling.BILINEAR)
    return np.asarray(im, dtype=np.uint8)


def _apply_grade(rgb_f32: np.ndarray, grade: str | None) -> np.ndarray:
    if grade != "cold_35mm":
        return rgb_f32
    luma = (
        0.2126 * rgb_f32[..., 0:1]
        + 0.7152 * rgb_f32[..., 1:2]
        + 0.0722 * rgb_f32[..., 2:3]
    )
    out = luma * 0.25 + rgb_f32 * 0.75
    out[..., 0] *= 0.92
    out[..., 2] *= 0.99
    return np.clip((out - 128.0) * 1.06 + 128.0, 0.0, 255.0)


def _probe_duration(path: Path) -> float:
    res = subprocess.run(
        [FP, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True,
    )
    if res.returncode != 0:
        return 0.0
    try:
        return float((res.stdout or "0").strip())
    except Exception:
        return 0.0


def _decode_outgoing_tail_frames(
    prev_ctx: dict[str, Any], n_blend: int, fps: int, w: int, h: int
) -> list[np.ndarray]:
    prev_sg = prev_ctx["sg"]
    prev_src: Path = prev_ctx["src_path"]
    prev_seg_dur = float(prev_ctx["seg_dur"])
    prev_trim_start = float(prev_sg.get("trim_start", 0.0))
    prev_speed = max(0.05, float(prev_sg.get("speed", 1.0)))
    if prev_sg.get("trim_end") is not None and float(prev_sg["trim_end"]) > prev_trim_start:
        t_end_src = float(prev_sg["trim_end"])
    else:
        t_end_src = prev_trim_start + prev_seg_dur * prev_speed

    clip_dur = _probe_duration(prev_src)
    tail_dur = n_blend / max(1, fps)
    if clip_dur > t_end_src + 0.05:
        ss = t_end_src
        ee = min(clip_dur, t_end_src + tail_dur)
    else:
        ss = max(0.0, (clip_dur if clip_dur > 0.0 else t_end_src) - tail_dur)
        ee = ss + tail_dur

    z1 = float(prev_sg.get("z1", prev_sg.get("z0", 1.0)))
    os_w = w if z1 <= 1.001 else _even(int(math.ceil(w * z1)))
    os_h = h if z1 <= 1.001 else _even(int(math.ceil(h * z1)))
    raw = _stream_video_segment_frames(
        prev_src, ss, ee, 1.0, tail_dur, n_blend, fps, os_w, os_h,
        float(prev_sg.get("blur_radius", 0.0)), float(prev_sg.get("crop_y_bias", 0.5)),
    )
    bright = float(prev_sg.get("brightness", 1.0))
    grade = prev_sg.get("grade")
    out: list[np.ndarray] = []
    for frm in raw:
        zoomed = _apply_micro_zoom(frm, w, h, z1).astype(np.float32) * bright
        out.append(_apply_grade(zoomed, grade))
    return out


def _apply_in_transition(work: np.ndarray, idx_in_seg: int, trans: str, n_trans: int = 6) -> np.ndarray:
    if trans == "dip_black" and idx_in_seg < n_trans:
        gain = 0.15 + 0.85 * _smoothstep(idx_in_seg / max(1, n_trans - 1))
        return np.clip(work * gain, 0.0, 255.0)
    if trans == "whip_pan" and idx_in_seg < 4:
        # 4-frame crisp vertical directional smear + shutter exposure snap
        strength = (4 - idx_in_seg) / 4.0
        shifts = (-32, -16, 0, 16, 32)
        acc = np.zeros_like(work, dtype=np.float32)
        for sh in shifts:
            px = int(round(sh * strength))
            acc += np.roll(work, shift=px, axis=0).astype(np.float32)
        shutter = 0.72 + 0.28 * (idx_in_seg / 3.0)
        return np.clip((acc / len(shifts)) * shutter, 0.0, 255.0)
    if trans == "flash_cut" and idx_in_seg < 3:
        boost = (62.0, 30.0, 12.0)[idx_in_seg]
        return np.clip(work + boost, 0.0, 255.0)
    if trans == "glitch_cut" and idx_in_seg < 3:
        h = work.shape[0]
        rgb_shift = (16, 10, 4)[idx_in_seg]
        out = work.copy()
        out[..., 0] = np.roll(work[..., 0], shift=rgb_shift, axis=1)
        out[..., 2] = np.roll(work[..., 2], shift=-rgb_shift, axis=1)
        tear_px = (44, -28, 12)[idx_in_seg]
        y1a, y1b = int(h * 0.26), int(h * 0.34)
        y2a, y2b = int(h * 0.48), int(h * 0.56)
        out[y1a:y1b] = np.roll(out[y1a:y1b], shift=tear_px, axis=1)
        out[y2a:y2b] = np.roll(out[y2a:y2b], shift=-tear_px, axis=1)
        pop = (1.15, 1.06, 1.02)[idx_in_seg]
        return np.clip(out * pop, 0.0, 255.0)
    return work


def _apply_out_transition(work: np.ndarray, idx_in_seg: int, n_frames: int, out_trans: str, n_trans: int = 6) -> np.ndarray:
    if out_trans == "dip_black" and idx_in_seg >= max(0, n_frames - n_trans):
        rem = max(0, n_frames - 1 - idx_in_seg)
        gain = 0.15 + 0.85 * _smoothstep(rem / max(1, n_trans - 1))
        return np.clip(work * gain, 0.0, 255.0)
    return work


def _write_timing_ledger(out_path: Path, ledger_rows: list[dict[str, Any]]) -> Path:
    json_p = Path(f"{out_path}.ledger.json")
    md_p = Path(f"{out_path}.ledger.md")
    json_p.write_text(json.dumps(ledger_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        f"# Timing Ledger · {out_path.name}",
        "",
        "| 成片时段 | 片段 ID | 来源 | 源片时长 | 截取区间 (`in-out`) | 速率 | 转场 (`in`/`out`) | 缓存 | 衔接说明 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in ledger_rows:
        t_rng = f"`{r['final_start']:.2f}–{r['final_end']:.2f}s`"
        src_dur = f"`{r['source_dur_s']:.2f}s`" if r["source_dur_s"] is not None else "—"
        trim_rng = f"`{r['retained_in']:.2f}–{r['retained_out']:.2f}s`" if r["retained_in"] is not None else "—"
        spd = f"`{r['effective_speed']:.2f}x`" if r["effective_speed"] is not None else "—"
        tr = f"`{r['in_transition']}` / `{r['out_transition']}`"
        ch = "HIT" if r["cache_hit"] else "RENDER"
        note = str(r.get("continuity_note") or "").replace("|", "/")
        lines.append(f"| {t_rng} | `{r['id']}` | `{r['source']}` | {src_dur} | {trim_rng} | {spd} | {tr} | {ch} | {note} |")
    md_p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return md_p


def _build_join_sheet(
    mp4_path: Path, out_jpg: Path, cuts: list[tuple[str, str, float, str]], max_dur: float
) -> None:
    if not cuts:
        return
    tmp_dir = Path(tempfile.mkdtemp(prefix="hybrid_join_"))
    try:
        tw, th = 240, 426
        gap, bar_h, pad, hdr_h = 8, 36, 16, 52
        div_w = 10
        row_w = 6 * tw + 5 * gap + div_w
        sheet_w = row_w + 2 * pad
        sheet_h = hdr_h + len(cuts) * (th + bar_h + pad) + pad
        sheet = Image.new("RGB", (sheet_w, sheet_h), (14, 16, 20))
        draw = ImageDraw.Draw(sheet)
        f_hdr = _load_font(22, "bold")
        f_lbl = _load_font(17, "bold")
        f_sm = _load_font(14, "bold")
        draw.text((pad, 13), f"Cut-Join Continuity Strip ({mp4_path.name})", font=f_hdr, fill=(240, 244, 248))

        offsets = (-0.24, -0.10, -0.03, 0.03, 0.10, 0.24)
        for r_idx, (prev_id, cur_id, t_cut, tr_name) in enumerate(cuts):
            y = hdr_h + pad + r_idx * (th + bar_h + pad)
            draw.rounded_rectangle([pad, y, pad + row_w, y + bar_h - 4], radius=7, fill=(26, 30, 38))
            draw.text(
                (pad + 10, y + 6),
                f"JOIN #{r_idx + 1} @ {t_cut:.2f}s | {prev_id} -> {cur_id}  [{tr_name}]",
                font=f_lbl,
                fill=(107, 235, 196),
            )
            y_img = y + bar_h
            for i, dt in enumerate(offsets):
                ts = max(0.02, min(max(0.05, max_dur - 0.04), t_cut + dt))
                f_png = tmp_dir / f"j_{r_idx}_{i}.png"
                subprocess.run(
                    [FF, "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{ts:.3f}", "-i", str(mp4_path), "-frames:v", "1", str(f_png)],
                    check=True,
                )
                extra_x = (gap + div_w) if i >= 3 else 0
                x = pad + i * (tw + gap) + extra_x
                if f_png.is_file():
                    with Image.open(f_png) as fim:
                        sheet.paste(fim.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS), (x, y_img))
                draw.rectangle([x, y_img, x + 78, y_img + 22], fill=(10, 12, 16))
                draw.text((x + 5, y_img + 3), f"{dt:+.2f}s", font=f_sm, fill=(255, 209, 102) if dt < 0 else (124, 232, 255))
            div_x = pad + 3 * tw + 3 * gap
            draw.rectangle([div_x, y_img, div_x + div_w - gap // 2, y_img + th], fill=(255, 180, 60))

        out_jpg.parent.mkdir(parents=True, exist_ok=True)
        _save_under_limit(sheet, out_jpg, 2_800_000)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def run_hybrid_engine(args: argparse.Namespace) -> None:
    t0 = time.perf_counter()
    plan_path = _resolve_path(args.plan)
    plan_dir = plan_path.parent
    plan = json.loads(plan_path.read_text(encoding="utf-8"))

    fps = int(plan.get("fps", 30))
    w = _even(int(plan.get("width", 1080)))
    h = _even(int(plan.get("height", 1920)))
    time_offset = float(plan.get("time_offset", 0.0))
    total_dur = float(args.seconds) if args.seconds is not None else float(plan["duration"])
    total_frames = int(round(total_dur * fps))

    timeline_path = _resolve_path(plan.get("timeline", "tts/timeline.json"), plan_dir)
    timeline_data = json.loads(timeline_path.read_text(encoding="utf-8"))
    subtitles = _flatten_subtitles(timeline_data, plan.get("highlights") or [])
    if time_offset != 0.0:
        shifted_subs: list[dict[str, Any]] = []
        for sub in subtitles:
            ns = float(sub["t"]) - time_offset
            ne = float(sub["e"]) - time_offset
            if ne > 0.0 and ns < total_dur:
                shifted_subs.append({**sub, "t": max(0.0, ns), "e": min(total_dur, ne)})
        subtitles = shifted_subs

    badges = plan.get("badges") or []
    hook_title = plan.get("hook_title")
    watermark = plan.get("watermark")
    progress_bar = bool(plan.get("progress_bar", True))
    grain_amp = float(plan.get("grain_amp", 1.5))

    default_html_rel = plan.get("motion_html", "film/motion_scenes.html")
    default_html_path = _resolve_path(default_html_rel, plan_dir)

    out_path = _resolve_path(args.out or plan.get("out") or "film/out/hybrid_preview.mp4")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cache_dir = _resolve_path(plan.get("cache_dir", "film/out/hybrid_cache"))
    cache_dir.mkdir(parents=True, exist_ok=True)

    segs_raw = [s for s in plan["segments"] if float(s["start"]) < total_dur]
    seg_jobs: list[tuple[dict[str, Any], int, int]] = []
    for idx, sg in enumerate(segs_raw):
        f0 = int(round(float(sg["start"]) * fps))
        f1 = total_frames if idx == len(segs_raw) - 1 else min(total_frames, int(round(float(sg["end"]) * fps)))
        if f1 > f0:
            seg_jobs.append((sg, f0, f1))

    scrim_keep, scrim_add = _build_scrim_overlay(w, h)
    grain_sheet = _build_grain_sheet(w, h, grain_amp, seed=77)
    browser = _MotionBrowser(w, h)

    seg_mp4s: list[Path] = []
    ledger_rows: list[dict[str, Any]] = []
    join_cuts: list[tuple[str, str, float, str]] = []
    prev_seg_ctx: dict[str, Any] | None = None
    cache_hits = 0

    try:
        for seg_i, (sg, f0, f1) in enumerate(seg_jobs):
            n_frames = f1 - f0
            t_s0 = f0 / fps
            t_s1 = f1 / fps
            seg_dur = t_s1 - t_s0
            seg_type = str(sg.get("type", "video"))
            in_trans = str(sg.get("in_transition", "cut"))
            out_trans = str(sg.get("out_transition", "none"))

            if seg_i > 0 and prev_seg_ctx is not None:
                join_cuts.append((str(prev_seg_ctx["sg"]["id"]), str(sg["id"]), t_s0, in_trans))

            src_sig: Any = None
            src_path = None
            top_src_path = None
            bot_src_path = None
            if seg_type == "video":
                src_path = _resolve_path(sg["source"], plan_dir)
                src_sig = _file_sig(src_path)
            elif seg_type == "split_video":
                top_src_path = _resolve_path(sg["top"]["source"], plan_dir)
                bot_src_path = _resolve_path(sg["bottom"]["source"], plan_dir)
                src_sig = {"top": _file_sig(top_src_path), "bottom": _file_sig(bot_src_path)}
            elif seg_type == "quad_video":
                quad_src_paths = [_resolve_path(c["source"], plan_dir) for c in sg["cells"]]
                src_sig = [_file_sig(p) for p in quad_src_paths]

            rel_subs = [s for s in subtitles if s["e"] > t_s0 and s["t"] < t_s1]
            rel_badges = [b for b in badges if float(b["end"]) > t_s0 and float(b["start"]) < t_s1]
            rel_hook = (
                hook_title
                if (hook_title and float(hook_title.get("end", 0.0)) > t_s0 and float(hook_title.get("start", 0.0)) < t_s1)
                else None
            )

            use_dissolve = (
                (in_trans == "soft_dissolve")
                and (prev_seg_ctx is not None)
                and (prev_seg_ctx["seg_type"] == "video")
                and (prev_seg_ctx["src_path"] is not None)
            )
            n_blend = max(2, min(n_frames // 2, int(round(float(sg.get("transition_sec", 0.24)) * fps)))) if use_dissolve else 0

            uses_html = (seg_type == "motion_html") or bool(sg.get("html_overlay"))
            seg_html_path = _resolve_path(sg["motion_html"], plan_dir) if sg.get("motion_html") else default_html_path
            seg_html_sig = _file_sig(seg_html_path) if (uses_html and seg_html_path.exists()) else None
            key_payload: dict[str, Any] = {
                "v": ENGINE_VERSION,
                "w": w,
                "h": h,
                "fps": fps,
                "f0": f0,
                "f1": f1,
                "total_dur": total_dur,
                "seg": sg,
                "src": src_sig,
                "html": seg_html_sig if uses_html else None,
                "subs": rel_subs,
                "badges": rel_badges,
                "hook": rel_hook,
                "watermark": watermark,
                "progress_bar": progress_bar,
                "grain_amp": grain_amp,
            }
            if time_offset != 0.0:
                key_payload["time_offset"] = time_offset
            if use_dissolve and prev_seg_ctx is not None:
                prev_sg = prev_seg_ctx["sg"]
                key_payload["prev_dissolve"] = {
                    "n_blend": n_blend,
                    "src": prev_seg_ctx["src_sig"],
                    "trim_start": prev_sg.get("trim_start"),
                    "trim_end": prev_sg.get("trim_end"),
                    "speed": prev_sg.get("speed"),
                    "seg_dur": prev_seg_ctx["seg_dur"],
                    "z1": prev_sg.get("z1", prev_sg.get("z0")),
                    "brightness": prev_sg.get("brightness"),
                    "grade": prev_sg.get("grade"),
                    "blur_radius": prev_sg.get("blur_radius"),
                    "crop_y_bias": prev_sg.get("crop_y_bias"),
                }
            sha = hashlib.sha256(json.dumps(key_payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
            seg_mp4 = cache_dir / f"{sg['id']}_{sha}.mp4"

            hit = False
            if not args.no_cache and seg_mp4.exists():
                info = _ffprobe_video_info(seg_mp4)
                if info.get("width") == w and info.get("height") == h and info.get("frames") == n_frames:
                    hit = True
                    cache_hits += 1

            if not hit:
                out_tail_frames: list[np.ndarray] | None = None
                if use_dissolve and prev_seg_ctx is not None and n_blend > 0:
                    out_tail_frames = _decode_outgoing_tail_frames(prev_seg_ctx, n_blend, fps, w, h)

                raw_frames: list[np.ndarray] | None = None
                top_frames: list[np.ndarray] | None = None
                bot_frames: list[np.ndarray] | None = None
                quad_frames: list[list[np.ndarray]] | None = None
                z0 = float(sg.get("z0", 1.0))
                z1 = float(sg.get("z1", z0))
                blur_r = float(sg.get("blur_radius", 0.0))
                bright = float(sg.get("brightness", 1.0))
                split_y = _even(int(sg.get("split_y", h // 2)))

                if seg_type == "video":
                    assert src_path is not None
                    max_z = max(1.0, z0, z1)
                    os_w = w if max_z <= 1.001 else _even(int(math.ceil(w * max_z)))
                    os_h = h if max_z <= 1.001 else _even(int(math.ceil(h * max_z)))
                    raw_frames = _stream_video_segment_frames(
                        src_path,
                        float(sg.get("trim_start", 0.0)),
                        float(sg["trim_end"]) if sg.get("trim_end") is not None else None,
                        float(sg.get("speed", 1.0)),
                        seg_dur,
                        n_frames,
                        fps,
                        os_w,
                        os_h,
                        blur_r,
                        float(sg.get("crop_y_bias", 0.5)),
                    )
                elif seg_type == "split_video":
                    assert top_src_path is not None and bot_src_path is not None
                    top_cfg, bot_cfg = sg["top"], sg["bottom"]
                    th, bh = split_y, h - split_y
                    tz_max = max(1.0, float(top_cfg.get("z0", 1.0)), float(top_cfg.get("z1", 1.0)))
                    bz_max = max(1.0, float(bot_cfg.get("z0", 1.0)), float(bot_cfg.get("z1", 1.0)))
                    top_frames = _stream_video_segment_frames(
                        top_src_path,
                        float(top_cfg.get("trim_start", 0.0)),
                        float(top_cfg["trim_end"]) if top_cfg.get("trim_end") is not None else None,
                        float(top_cfg.get("speed", 1.0)),
                        seg_dur,
                        n_frames,
                        fps,
                        w if tz_max <= 1.001 else _even(int(math.ceil(w * tz_max))),
                        th if tz_max <= 1.001 else _even(int(math.ceil(th * tz_max))),
                        float(top_cfg.get("blur_radius", 0.0)),
                        float(top_cfg.get("crop_y_bias", 0.5)),
                    )
                    bot_frames = _stream_video_segment_frames(
                        bot_src_path,
                        float(bot_cfg.get("trim_start", 0.0)),
                        float(bot_cfg["trim_end"]) if bot_cfg.get("trim_end") is not None else None,
                        float(bot_cfg.get("speed", 1.0)),
                        seg_dur,
                        n_frames,
                        fps,
                        w if bz_max <= 1.001 else _even(int(math.ceil(w * bz_max))),
                        bh if bz_max <= 1.001 else _even(int(math.ceil(bh * bz_max))),
                        float(bot_cfg.get("blur_radius", 0.0)),
                        float(bot_cfg.get("crop_y_bias", 0.5)),
                    )
                elif seg_type == "quad_video":
                    cw, ch = _even(w // 2), _even(h // 2)
                    quad_frames = []
                    for cell in sg["cells"]:
                        cp = _resolve_path(cell["source"], plan_dir)
                        cz_max = max(1.0, float(cell.get("z0", 1.0)), float(cell.get("z1", 1.0)))
                        quad_frames.append(
                            _stream_video_segment_frames(
                                cp,
                                float(cell.get("trim_start", 0.0)),
                                float(cell["trim_end"]) if cell.get("trim_end") is not None else None,
                                float(cell.get("speed", 1.0)),
                                seg_dur,
                                n_frames,
                                fps,
                                cw if cz_max <= 1.001 else _even(int(math.ceil(cw * cz_max))),
                                ch if cz_max <= 1.001 else _even(int(math.ceil(ch * cz_max))),
                                float(cell.get("blur_radius", 0.0)),
                                float(cell.get("crop_y_bias", 0.5)),
                            )
                        )

                ov_spec = sg.get("html_overlay")
                tmp_mp4 = seg_mp4.with_suffix(".tmp.mp4")
                ff_cmd = [
                    FF, "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "pipe:0",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-an",
                    str(tmp_mp4),
                ]
                proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
                assert proc.stdin is not None
                pad = grain_sheet.shape[0] - h
                try:
                    for idx_local in range(n_frames):
                        g_f = f0 + idx_local
                        t_g = g_f / fps
                        t_loc = t_g - float(sg["start"])
                        u = _clamp(t_loc / max(1e-6, seg_dur), 0.0, 1.0)

                        if seg_type == "motion_html":
                            base_rgb = browser.render_frame(
                                seg_html_path, str(sg["scene"]), t_loc, seg_dur, sg.get("params"), transparent=False
                            )
                            work = base_rgb.astype(np.float32)
                        elif seg_type == "split_video":
                            assert top_frames is not None and bot_frames is not None
                            top_cfg, bot_cfg = sg["top"], sg["bottom"]
                            th, bh = split_y, h - split_y
                            tz = float(top_cfg.get("z0", 1.0)) + (float(top_cfg.get("z1", 1.0)) - float(top_cfg.get("z0", 1.0))) * _smoothstep(u)
                            bz = float(bot_cfg.get("z0", 1.0)) + (float(bot_cfg.get("z1", 1.0)) - float(bot_cfg.get("z0", 1.0))) * _smoothstep(u)
                            t_rgb = _apply_grade(_apply_micro_zoom(top_frames[idx_local], w, th, tz).astype(np.float32) * float(top_cfg.get("brightness", 1.0)), top_cfg.get("grade"))
                            b_rgb = _apply_grade(_apply_micro_zoom(bot_frames[idx_local], w, bh, bz).astype(np.float32) * float(bot_cfg.get("brightness", 1.0)), bot_cfg.get("grade"))
                            work = np.concatenate([t_rgb, b_rgb], axis=0)
                        elif seg_type == "quad_video":
                            assert quad_frames is not None
                            cw, ch = _even(w // 2), _even(h // 2)
                            c_out = []
                            for ci, cell in enumerate(sg["cells"]):
                                cz = float(cell.get("z0", 1.0)) + (float(cell.get("z1", 1.0)) - float(cell.get("z0", 1.0))) * _smoothstep(u)
                                c_rgb = _apply_grade(_apply_micro_zoom(quad_frames[ci][idx_local], cw, ch, cz).astype(np.float32) * float(cell.get("brightness", 1.0)), cell.get("grade"))
                                c_out.append(c_rgb)
                            top_row = np.concatenate([c_out[0], c_out[1]], axis=1)
                            bot_row = np.concatenate([c_out[2], c_out[3]], axis=1)
                            work = np.concatenate([top_row, bot_row], axis=0)
                        else:
                            assert raw_frames is not None
                            zoom = z0 + (z1 - z0) * _smoothstep(u)
                            base_rgb = _apply_micro_zoom(raw_frames[idx_local], w, h, zoom)
                            work = _apply_grade(base_rgb.astype(np.float32) * bright, sg.get("grade"))

                        # Vertical scrims preserve dark HUD/subtitle bands smoothly
                        work = work * scrim_keep + scrim_add

                        # Smooth footage-layer dissolve (before HUD & subtitles so typography stays crisp)
                        if out_tail_frames is not None and idx_local < len(out_tail_frames):
                            out_rgb = out_tail_frames[idx_local] * scrim_keep + scrim_add
                            alpha = _smoothstep((idx_local + 1) / (len(out_tail_frames) + 1))
                            work = out_rgb * (1.0 - alpha) + work * alpha

                        # Transparent Chromium AR / dossier overlay composited above footage & below HUD
                        if ov_spec:
                            ov_off = float(ov_spec.get("start_offset", 0.0))
                            if t_loc >= ov_off:
                                ov_t = t_loc - ov_off
                                ov_dur = max(0.1, seg_dur - ov_off)
                                ov_rgba = browser.render_frame(
                                    seg_html_path, str(ov_spec["scene"]), ov_t, ov_dur, ov_spec.get("params"), transparent=True
                                )
                                a_ov = ov_rgba[..., 3:4].astype(np.float32) / 255.0
                                work = work * (1.0 - a_ov) + ov_rgba[..., :3].astype(np.float32) * a_ov

                        # Subtle Kodak 500T film grain
                        ox = (g_f * 17 + 7) % pad
                        oy = (g_f * 29 + 13) % pad
                        work = np.clip(work + grain_sheet[oy : oy + h, ox : ox + w, None], 0.0, 255.0)

                        # Entry & exit transitions
                        work = _apply_in_transition(work, idx_local, in_trans)
                        work = _apply_out_transition(work, idx_local, n_frames, out_trans)

                        # Consistent documentary HUD & subtitles
                        hud = _render_hud_and_subtitles(
                            w, h, t_g, total_dur, rel_subs, rel_badges, rel_hook, watermark, progress_bar
                        )
                        if hud is not None:
                            a_h = hud[..., 3:4].astype(np.float32) / 255.0
                            work = work * (1.0 - a_h) + hud[..., :3].astype(np.float32) * a_h

                        proc.stdin.write(np.clip(work, 0, 255).astype(np.uint8).tobytes())
                    proc.stdin.close()
                    rc = proc.wait()
                    if rc != 0:
                        err = proc.stderr.read().decode("utf-8", "ignore") if proc.stderr else ""
                        raise RuntimeError(f"FFmpeg segment encode failed ({sg['id']}): {err}")
                    os.replace(tmp_mp4, seg_mp4)
                finally:
                    if tmp_mp4.exists():
                        tmp_mp4.unlink(missing_ok=True)

            seg_mp4s.append(seg_mp4)

            if seg_type == "video" and src_path is not None:
                s_dur = _probe_duration(src_path)
                ts_a = float(sg.get("trim_start", 0.0))
                if sg.get("trim_end") is not None and float(sg["trim_end"]) > ts_a:
                    ts_b = float(sg["trim_end"])
                    eff_spd = (ts_b - ts_a) / max(1e-6, seg_dur)
                else:
                    eff_spd = max(0.05, float(sg.get("speed", 1.0)))
                    ts_b = ts_a + seg_dur * eff_spd
                src_label = str(sg["source"])
            else:
                s_dur, ts_a, ts_b, eff_spd = None, None, None, None
                src_label = str(sg.get("scene") or seg_type)

            ledger_rows.append(
                {
                    "id": str(sg["id"]),
                    "type": seg_type,
                    "source": src_label,
                    "final_start": round(t_s0, 3),
                    "final_end": round(t_s1, 3),
                    "source_dur_s": round(s_dur, 3) if s_dur is not None else None,
                    "retained_in": round(ts_a, 3) if ts_a is not None else None,
                    "retained_out": round(ts_b, 3) if ts_b is not None else None,
                    "effective_speed": round(eff_spd, 3) if eff_spd is not None else None,
                    "in_transition": in_trans,
                    "out_transition": out_trans,
                    "cache_hit": hit,
                    "continuity_note": str(sg.get("continuity_note", "")),
                }
            )
            prev_seg_ctx = {
                "sg": sg,
                "seg_type": seg_type,
                "src_path": src_path,
                "src_sig": src_sig,
                "seg_dur": seg_dur,
            }
    finally:
        browser.close()

    tmp_dir = Path(tempfile.mkdtemp(prefix="hybrid_mix_"))
    try:
        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in seg_mp4s) + "\n", encoding="utf-8")
        silent_mp4 = tmp_dir / "silent.mp4"
        subprocess.run(
            [FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(silent_mp4)],
            check=True,
        )

        audio_wav, loud_stats = _mix_hybrid_audio(plan, timeline_data, total_dur, tmp_dir, time_offset=time_offset)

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
        f"HYBRID_RENDER_OK out={out_path} res={w}x{h} fps={fps} frames={total_frames} dur={total_dur:.2f}s "
        f"segments={len(seg_jobs)} cache_hits={cache_hits}/{len(seg_jobs)} elapsed={elapsed:.2f}s"
    )
    if loud_stats:
        print(
            f"LOUDNORM_INPUT I={loud_stats.get('input_i')} TP={loud_stats.get('input_tp')} "
            f"LRA={loud_stats.get('input_lra')} target=-14.0LUFS"
        )

    ledger_md = _write_timing_ledger(out_path, ledger_rows)
    print(f"TIMING_LEDGER out={ledger_md}")

    if args.audit_grid:
        stamps = plan.get("audit_stamps")
        if not stamps:
            stamps = [(round((i + 0.5) * total_dur / 9.0, 2), f"s{i+1}") for i in range(9)]
        else:
            stamps = [(float(s["t"]), str(s.get("label", f"{s['t']}s"))) for s in stamps]
        audit_path = _resolve_path(args.audit_grid)
        _build_audit_grid(out_path, audit_path, stamps)
        print(f"AUDIT_GRID out={audit_path}")

    if args.join_sheet:
        join_path = _resolve_path(args.join_sheet)
        _build_join_sheet(out_path, join_path, join_cuts, total_dur)
        print(f"JOIN_SHEET out={join_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Route 1 Hybrid Documentary Engine")
    ap.add_argument("plan", help="Path to hybrid_plan.json")
    ap.add_argument("--out", help="Output MP4 path (overrides plan.out)")
    ap.add_argument("--audit-grid", help="Output 3x3 audit JPG path")
    ap.add_argument("--join-sheet", help="Output 6-panel cut-join continuity strip JPG path")
    ap.add_argument("--no-cache", action="store_true", help="Force re-render all segment caches")
    ap.add_argument("--seconds", type=float, default=None, help="Optional max duration override in seconds")
    args = ap.parse_args()
    run_hybrid_engine(args)


if __name__ == "__main__":
    main()
