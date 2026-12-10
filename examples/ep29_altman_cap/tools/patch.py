"""局部帧级热补丁（patch.sh 的 跨平台通用版）：
只重渲指定的一个或多个 [起秒, 止秒] 区间，按精确帧号替换进 film/out/video_master.mp4，
强制校验 30fps 与总帧数一帧不差后，无损复用原音轨输出新成片！
用法:
  python tools/patch.py 43.9 48.1 [5.3 6.95 ...] [--out 成片文件名.mp4]
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FF, FP, PY, ROOT

os.chdir(ROOT)
DEFAULT_OUT = "奥特曼喊刹车_AI智力设限_v1.mp4"


def _probe_video(mp4: Path) -> tuple[str, int]:
    out = subprocess.run(
        [FP, "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate,nb_read_packets", "-of", "csv=p=0", str(mp4)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    parts = [x.strip() for x in out.split(",") if x.strip()]
    # ffprobe csv 顺序按 stream 字段声明顺序（通常 r_frame_rate,nb_read_packets）
    if "/" in parts[0]:
        return parts[0], int(parts[1])
    return parts[1], int(parts[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ranges", nargs="+", type=float, help="成对的 起秒 止秒 [起秒 止秒 ...]")
    ap.add_argument("--out", default=os.environ.get("BASE", DEFAULT_OUT))
    args = ap.parse_args()

    if len(args.ranges) % 2 != 0:
        raise SystemExit("区间参数必须成对传入：起秒 止秒 [起秒 止秒 ...]")

    out_dir = ROOT / "film" / "out"
    master = out_dir / "video_master.mp4"
    v1 = out_dir / "video_v1.mp4"
    if not master.is_file():
        if v1.is_file():
            shutil.copy2(v1, master)
        else:
            raise FileNotFoundError("未找到 film/out/video_master.mp4，请先运行 build_v1.py 生成首版母版。")

    fps_str0, nf0 = _probe_video(master)

    # 转为帧区间并按时间排序合并重叠段
    raw_segs = sorted((round(args.ranges[2 * k] * 30), round(args.ranges[2 * k + 1] * 30)) for k in range(len(args.ranges) // 2))
    segs: list[list[int]] = []
    for fa, fb in raw_segs:
        fa = max(0, min(nf0, fa))
        fb = max(fa + 1, min(nf0, fb))
        if segs and fa <= segs[-1][1]:
            segs[-1][1] = max(segs[-1][1], fb)
        else:
            segs.append([fa, fb])

    t0 = time.time()
    procs = []
    patch_files = []
    logs = []
    for k, (fa, fb) in enumerate(segs):
        p_mp4 = out_dir / f"patch_{k}.mp4"
        p_log = out_dir / f"patch_{k}.log"
        patch_files.append(p_mp4)
        fh = open(p_log, "w", encoding="utf-8")
        logs.append((fh, p_log))
        p = subprocess.Popen(
            [PY, str(ROOT / "tools" / "render.py"), "clip", str(p_mp4), f"{fa / 30.0:.6f}", f"{fb / 30.0:.6f}"],
            stdout=fh,
            stderr=subprocess.STDOUT,
        )
        procs.append((k, p))

    for k, p in procs:
        rc = p.wait()
        logs[k][0].close()
        if rc != 0:
            raise RuntimeError(f"补丁段 {k} 渲染失败:\n" + logs[k][1].read_text(encoding="utf-8", errors="replace"))

    # 组装精确帧级 trim + concat 滤镜图
    inputs = ["-i", str(master)]
    for pf in patch_files:
        inputs += ["-i", str(pf)]

    fc_parts = []
    concat_labels = []
    prev = 0
    for k, (fa, fb) in enumerate(segs):
        if fa > prev:
            fc_parts.append(f"[0:v]trim=start_frame={prev}:end_frame={fa},setpts=PTS-STARTPTS[b{k}]")
            concat_labels.append(f"[b{k}]")
        fc_parts.append(f"[{k + 1}:v]setpts=PTS-STARTPTS[p{k}]")
        concat_labels.append(f"[p{k}]")
        prev = fb
    if prev < nf0:
        fc_parts.append(f"[0:v]trim=start_frame={prev}:end_frame={nf0},setpts=PTS-STARTPTS[bz]")
        concat_labels.append("[bz]")

    fc = ";".join(fc_parts) + f";{''.join(concat_labels)}concat=n={len(concat_labels)}:v=1:a=0[v]"
    patched = out_dir / "video_patched.mp4"
    subprocess.run([
        FF, "-y", "-v", "error", *inputs,
        "-filter_complex", fc, "-map", "[v]",
        "-r", "30", "-fps_mode", "cfr",
        "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-level", "4.2", "-crf", "15", "-maxrate", "18M", "-bufsize", "36M", "-pix_fmt", "yuv420p", "-threads", "4",
        str(patched),
    ], check=True)

    fps_str1, nf1 = _probe_video(patched)
    if fps_str1 != "30/1" or nf1 != nf0:
        raise RuntimeError(f"局部补渲后帧率/帧数不一致！原母版: {fps_str0},{nf0} 帧；补后: {fps_str1},{nf1} 帧")

    shutil.copy2(patched, master)
    audio_wav = out_dir / "audio_v1.wav"
    if not audio_wav.is_file():
        subprocess.run([PY, str(ROOT / "tools" / "score.py"), str(audio_wav)], check=True)

    out_mp4 = args.out if args.out.endswith(".mp4") else (args.out + ".mp4")
    final_path = ROOT / out_mp4
    subprocess.run([
        FF, "-y", "-v", "error",
        "-i", str(patched), "-i", str(audio_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", "-shortest",
        str(final_path),
    ], check=True)
    print(f"PATCH_DONE {final_path} | 补丁帧区间={segs} | 校验通过 30/1, {nf1} 帧 | 耗时 {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
