"""闷点扫描（沙盒内可直接运行）：
按 10fps 解码为 108x192 灰度图，挖除字幕带(1520-1740px)、右上角标和底部进度条，
检查每个起点 t 在 [t, t+2s] 窗口内的最大平均像素灰度差；低于阈值(默认 3.0)即判定为“连续 2 秒画面基本不动”。
用法: python tools/dull_scan.py 成片.mp4 [阈值=3.0]
"""
import os
import subprocess
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FF, ROOT

def main():
    mp4 = os.path.abspath(sys.argv[1])
    os.chdir(ROOT)
    th = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
    w, h, fps = 108, 192, 10
    raw = subprocess.run(
        [FF, "-v", "error", "-i", mp4, "-vf", f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
        capture_output=True, check=True,
    ).stdout
    F = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)

    mask = np.ones((h, w), bool)
    mask[int(h * 1520 / 1920): int(h * 1740 / 1920), :] = False   # 字幕带
    mask[: int(h * 130 / 1920), int(w * 0.6):] = False            # 右上角标
    mask[-3:, :] = False                                          # 进度条

    n, win = len(F), 2 * fps
    if n <= win:
        print(f"视频短于 2 秒 (帧数={n} @10fps)，跳过 2 秒窗口扫描。\nDULL_SEGS 0")
        return

    M = np.zeros(n)
    for i in range(n - 1):
        j = min(n, i + win + 1)
        M[i] = max(float(np.abs(F[k][mask] - F[i][mask]).mean()) for k in range(i + 1, j))

    bad = [i for i in range(n - win) if M[i] < th]
    segs: list[list[int]] = []
    for i in bad:
        if segs and i <= segs[-1][1] + 1:
            segs[-1][1] = i
        else:
            segs.append([i, i])

    print(f"采样帧数 {n} (@10fps)，阈值 {th}（0–255 去字幕遮罩平均灰度差）")
    for a, b in segs:
        print(f"  闷段: {a / fps:.1f}s – {(b + win) / fps:.1f}s  最小变化 {M[a:b + 1].min():.2f}")
    print("DULL_SEGS", len(segs))
    secs = [(s, float(M[s * fps:(s + 1) * fps].min())) for s in range(int((n - win) / fps))]
    curve = " ".join(f"{s}:{v:.1f}" for s, v in secs)
    print("每秒最小 2 秒窗口变化:", curve)
    lowest: list[tuple[int, float]] = []
    for s, v in sorted(secs, key=lambda x: x[1]):
        if all(abs(s - ps) >= 2 for ps, _ in lowest):
            lowest.append((s, v))
        if len(lowest) >= 3:
            break
    if lowest:
        print("最低运动量复核 Top 3:", ", ".join(f"{s}s–{s + 2}s({v:.2f})" for s, v in lowest))


if __name__ == "__main__":
    main()
