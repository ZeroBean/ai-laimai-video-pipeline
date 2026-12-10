"""把关键帧或抽查帧拼成带标签的高清总览网格（默认单格 720×1280 高清输出，自适应压缩严控 ≤ 3MB）：
用法:
  python tools/grid.py kf/关键帧总览_v1.jpg kf/kf01.jpg kf/kf02.jpg ...
  python tools/grid.py --max-mb 2.95 kf/关键帧总览_v1.jpg kf/kf01.jpg ...
"""
import argparse
import glob
import io
import os
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import FONT, ROOT

os.chdir(ROOT)


def _build_canvas(fs: list[str], w: int, h: int, cols: int) -> Image.Image:
    gap = max(10, round(w * 0.018))
    head = max(44, round(w * 0.078))
    ft_sz = max(24, round(head * 0.62))
    try:
        ft = ImageFont.truetype(FONT, ft_sz)
    except Exception:
        ft = ImageFont.load_default()

    rows = (len(fs) + cols - 1) // cols
    cw = cols * w + (cols + 1) * gap
    ch = rows * (h + head) + (rows + 1) * gap
    canvas = Image.new("RGB", (cw, ch), "#1B1D20")
    draw = ImageDraw.Draw(canvas)
    for i, f in enumerate(fs):
        x = gap + (i % cols) * (w + gap)
        y = gap + (i // cols) * (h + head + gap)
        stem = Path(f).stem
        label = stem.replace("still_", "") + ("s" if "still_" in stem else "")
        draw.text((x + 6, y + max(4, (head - ft_sz) // 2 - 2)), label, font=ft, fill="#FFD54A")
        im = Image.open(f).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
        canvas.paste(im, (x, y + head))
    return canvas


def _save_under_limit(canvas: Image.Image, out: Path, max_bytes: int) -> tuple[tuple[int, int], int, int]:
    cur = canvas
    for _scale_try in range(4):
        for q, sub in ((94, 0), (92, 0), (90, 0), (88, 1), (85, 1), (82, 2), (78, 2), (74, 2)):
            buf = io.BytesIO()
            cur.save(buf, format="JPEG", quality=q, subsampling=sub, optimize=True, progressive=True)
            data = buf.getvalue()
            if len(data) <= max_bytes:
                out.write_bytes(data)
                return cur.size, q, len(data)
        nw = max(720, round(cur.width * 0.88))
        nh = max(720, round(cur.height * 0.88))
        cur = cur.resize((nw, nh), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    cur.save(buf, format="JPEG", quality=70, subsampling=2, optimize=True)
    data = buf.getvalue()
    out.write_bytes(data)
    return cur.size, 70, len(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-mb", type=float, default=2.95, help="总览图体积上限（MB，默认 2.95 严控 3MB 以内）")
    ap.add_argument("--tile-w", type=int, default=0, help="单格宽度（0=自动：≤8张用720px，更多用540px）")
    ap.add_argument("out")
    ap.add_argument("inputs", nargs="+")
    args = ap.parse_args()

    fs: list[str] = []
    for arg in args.inputs:
        expanded = sorted(glob.glob(arg))
        fs.extend(expanded if expanded else [arg])
    if not fs:
        raise SystemExit("未传入任何图片路径")

    cols = 4 if len(fs) in (4, 7, 8) else (3 if len(fs) in (3, 5, 6) else min(6, len(fs)))
    w = args.tile_w or (720 if len(fs) <= 8 else 540)
    h = round(w * 16 / 9)

    canvas = _build_canvas(fs, w, h, cols)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    max_bytes = int(args.max_mb * 1024 * 1024)
    (ow, oh), q, nbytes = _save_under_limit(canvas, out_path, max_bytes)
    print(f"GRID_DONE {args.out} ({len(fs)} images | {ow}x{oh} | q={q} | {nbytes / 1024 / 1024:.2f} MB)")


if __name__ == "__main__":
    main()
