"""全片多进程并行流式渲染 + 音轨响度标准化合成（build_v1.sh 的 跨平台纯 Python 并行流式版）：
用法:
  python tools/build_v1.py [输出文件名.mp4] [--workers 2]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FF, FP, PY, ROOT

os.chdir(ROOT)
DEFAULT_OUT = "奥特曼喊刹车_AI智力设限_v1.mp4"


def _read_total() -> float:
    tl_json = ROOT / "tts" / "timeline.json"
    if tl_json.is_file():
        tl = json.loads(tl_json.read_text(encoding="utf-8"))
        return round(tl[-1]["e"] + 1.4, 2)
    tl_js = (ROOT / "film" / "timeline.js").read_text(encoding="utf-8")
    m = re.search(r"const\s+TOTAL\s*=\s*([0-9.]+)", tl_js)
    if not m:
        raise RuntimeError("无法从 timeline.json 或 timeline.js 读取 TOTAL 时长")
    return float(m.group(1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default=DEFAULT_OUT)
    ap.add_argument("--workers", type=int, default=2, help="并行 Chrome 渲染进程数（推荐 2~3）")
    args = ap.parse_args()

    out_mp4 = args.out if args.out.endswith(".mp4") else (args.out + ".mp4")
    total = _read_total()
    total_frames = round(total * 30)
    workers = max(1, min(args.workers, max(1, total_frames // 30)))

    out_dir = ROOT / "film" / "out"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 按精确帧边界切分给多个 worker，避免拼接处产生重复帧或丢帧
    bounds = [round(total_frames * k / workers) for k in range(workers + 1)]
    procs = []
    part_files = []
    log_handles = []
    t0 = time.time()
    print(f"开始全片并行渲染: 总时长 {total}s ({total_frames} 帧 @30fps)，并发进程={workers}", flush=True)

    for k in range(workers):
        a_sec = bounds[k] / 30.0
        b_sec = bounds[k + 1] / 30.0
        part_mp4 = out_dir / f"v1_part{k}.mp4"
        part_log = out_dir / f"v1_part{k}.log"
        part_files.append(part_mp4)
        fh = open(part_log, "w", encoding="utf-8")
        log_handles.append(fh)
        p = subprocess.Popen(
            [PY, str(ROOT / "tools" / "render.py"), "clip", str(part_mp4), f"{a_sec:.6f}", f"{b_sec:.6f}"],
            stdout=fh,
            stderr=subprocess.STDOUT,
        )
        procs.append((k, p, part_log))

    failed = []
    for k, p, part_log in procs:
        rc = p.wait()
        log_handles[k].close()
        if rc != 0:
            failed.append((k, part_log.read_text(encoding="utf-8", errors="replace")))
        else:
            print(f"  分片 {k} 完成 ({bounds[k]}..{bounds[k+1]} 帧)", flush=True)

    if failed:
        for k, txt in failed:
            print(f"=== 分片 {k} 失败日志 ===\n{txt}", file=sys.stderr)
        raise SystemExit(1)

    parts_txt = out_dir / "v1_parts.txt"
    parts_txt.write_text(
        "\n".join(f"file '{p.resolve().as_posix()}'" for p in part_files) + "\n",
        encoding="utf-8",
    )
    video_v1 = out_dir / "video_v1.mp4"
    video_master = out_dir / "video_master.mp4"
    subprocess.run([FF, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(parts_txt), "-c", "copy", str(video_v1)], check=True)
    shutil.copy2(video_v1, video_master)

    audio_wav = out_dir / "audio_v1.wav"
    subprocess.run([PY, str(ROOT / "tools" / "score.py"), str(audio_wav)], check=True)

    final_path = ROOT / out_mp4
    subprocess.run([
        FF, "-y", "-v", "error",
        "-i", str(video_v1), "-i", str(audio_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", "-shortest",
        str(final_path),
    ], check=True)

    probe = subprocess.run(
        [FP, "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets,r_frame_rate", "-of", "csv=p=0", str(final_path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    print(f"BUILD_DONE {final_path} | probe={probe} (期望 30/1,{total_frames}) | 总耗时 {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
