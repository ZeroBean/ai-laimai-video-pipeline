"""快速视频缩略图总览（输入端跳抽，高清单格 480px 且自适应压控 ≤ 3MB；挑素材入点、成片查台标/记者字卡必用）：
用法: python tools/fsheet.py 视频路径 张数 输出.jpg [起秒 止秒]
"""
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FF, FONT, FP, ROOT


def _save_under_limit(canvas: Image.Image, out_path: Path, max_bytes: int = int(2.95 * 1024 * 1024)) -> tuple[int, int]:
    cur = canvas
    for _ in range(3):
        for q, sub in ((92, 0), (90, 0), (88, 1), (85, 1), (80, 2), (75, 2)):
            buf = io.BytesIO()
            cur.save(buf, format="JPEG", quality=q, subsampling=sub, optimize=True, progressive=True)
            data = buf.getvalue()
            if len(data) <= max_bytes:
                out_path.write_bytes(data)
                return q, len(data)
        cur = cur.resize((round(cur.width * 0.88), round(cur.height * 0.88)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    cur.save(buf, format="JPEG", quality=72, subsampling=2, optimize=True)
    data = buf.getvalue()
    out_path.write_bytes(data)
    return 72, len(data)


def main():
    v, n, out = os.path.abspath(sys.argv[1]), int(sys.argv[2]), os.path.abspath(sys.argv[3])
    os.chdir(ROOT)
    r0 = subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "json", v], capture_output=True, text=True, check=True)
    dur = float(json.loads(r0.stdout)["format"]["duration"])
    a = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
    b = float(sys.argv[5]) if len(sys.argv) > 5 else max(a + 0.1, dur - 0.5)
    ts = [a + (b - a) * i / max(1, n - 1) for i in range(n)]

    tile_w = 480 if n <= 24 else 360
    try:
        ft = ImageFont.truetype(FONT, 28 if tile_w >= 480 else 22)
    except Exception:
        ft = ImageFont.load_default()

    ims = []
    for t in ts:
        r = subprocess.run([FF, "-v", "error", "-ss", f"{t:.2f}", "-i", v, "-frames:v", "1", "-vf", f"scale={tile_w}:-2:flags=lanczos", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
        if not r.stdout:
            continue
        im = Image.open(io.BytesIO(r.stdout)).convert("RGB")
        d = ImageDraw.Draw(im)
        bw, bh = (118, 38) if tile_w >= 480 else (96, 30)
        d.rectangle((0, 0, bw, bh), fill="black")
        d.text((8, 3), f"{t:.1f}s", font=ft, fill="yellow")
        ims.append(im)

    if not ims:
        raise RuntimeError("未能抽取到任何视频帧")
    w, h = ims[0].size
    cols = min(6, len(ims))
    rows = (len(ims) + cols - 1) // cols
    S = Image.new("RGB", (w * cols, h * rows), "#222222")
    for j, im in enumerate(ims):
        S.paste(im, ((j % cols) * w, (j // cols) * h))
    out_p = Path(out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    q, nbytes = _save_under_limit(S, out_p)
    print(f"FSHEET_DONE {out} | {len(ims)} frames | {S.width}x{S.height} | q={q} | {nbytes / 1024 / 1024:.2f} MB | video_dur={dur:.1f}s")


if __name__ == "__main__":
    main()
