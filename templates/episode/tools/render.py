"""浏览器无头逐帧渲染引擎（Playwright + FFmpeg image2pipe 零落盘流式版，无需 Node.js）：
支持三种模式：
  1. 关键帧渲染：python tools/render.py kf 1 2 5 8        -> 输出 kf/kf01.jpg ...
  2. 单帧抽查  ：python tools/render.py stills 1.0 4.5 9  -> 输出 film/out/still_1.00.jpg ...
  3. 片段视频流：python tools/render.py clip film/out/partA.mp4 0 45.0 [--fps 30]
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import CHROME, FF, ROOT

os.chdir(ROOT)


def sync_manifests():
    """自动扫描 film/img/ 生成预加载清单，确保 seqinfo.js 存在，免去手改 index.html。"""
    film_dir = ROOT / "film"
    img_dir = film_dir / "img"
    img_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(
        p.name for p in img_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
    )
    (film_dir / "img_manifest.js").write_text(f"window.IMG_MANIFEST = {json.dumps(files, ensure_ascii=False)};\n", encoding="utf-8")
    seq_js = film_dir / "seqinfo.js"
    if not seq_js.is_file():
        seq_js.write_text("const SEQN = {};\nwindow.SEQN = SEQN;\n", encoding="utf-8")


def main():
    if len(sys.argv) < 2:
        raise SystemExit("用法: python tools/render.py <kf|stills|clip> ...")

    mode = sys.argv[1]
    args = sys.argv[2:]
    sync_manifests()

    film_dir = ROOT / "film"
    out_dir = film_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    kf_dir = ROOT / "kf"
    kf_dir.mkdir(parents=True, exist_ok=True)

    html_file = film_dir / ("index_kf.html" if mode == "kf" else "index.html")
    if not html_file.is_file():
        raise FileNotFoundError(f"缺少渲染页面: {html_file}")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=CHROME,
            headless=True,
            args=["--no-sandbox", "--disable-gpu", "--enable-unsafe-swiftshader", "--hide-scrollbars", "--allow-file-access-from-files"],
        )
        page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)

        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("console", lambda msg: print("console:", msg.text) if msg.type in ("error", "warning") else None)

        page.goto(html_file.resolve().as_uri(), wait_until="load", timeout=120000)
        page.wait_for_function("() => window.READY === true", timeout=120000)
        if errors:
            browser.close()
            raise RuntimeError("页面脚本报错:\n" + "\n".join(errors))

        if mode == "kf":
            for raw_n in args:
                n = int(raw_n)
                page.evaluate("""async n => {
                    renderKF(n);
                    await document.fonts.ready;
                    await Promise.all([...document.images].map(i => i.decode ? i.decode().catch(() => 0) : 0));
                    await new Promise(r => setTimeout(r, 350));
                }""", n)
                if errors:
                    raise RuntimeError("renderKF 报错:\n" + "\n".join(errors))
                out_p = kf_dir / f"kf{n:02d}.jpg"
                page.locator("#wrap").screenshot(path=str(out_p), type="jpeg", quality=92)
                print("kf", n, "->", out_p, flush=True)
            browser.close()
            return

        # 预热字体与全片关键状态
        page.evaluate("""async () => {
            if (typeof TOTAL !== 'undefined' && typeof render === 'function') {
                const step = Math.max(0.8, TOTAL / 40);
                for (let t = 0; t < TOTAL; t += step) render(t);
            }
            await document.fonts.ready;
            await new Promise(r => setTimeout(r, 600));
            await document.fonts.ready;
        }""")
        if errors:
            browser.close()
            raise RuntimeError("render(t) 预热报错:\n" + "\n".join(errors))

        def settle(t_sec: float):
            page.evaluate("""async t => {
                render(t);
                await Promise.all(
                    [...document.images, ...document.querySelectorAll('image')].map(x => x.decode ? x.decode().catch(() => 0) : 0)
                );
            }""", t_sec)
            if errors:
                raise RuntimeError(f"render({t_sec:.3f}) 报错:\n" + "\n".join(errors))

        if mode == "stills":
            for raw_t in args:
                t_val = float(raw_t)
                settle(t_val)
                out_p = out_dir / f"still_{t_val:.2f}.jpg"
                page.screenshot(path=str(out_p), type="jpeg", quality=90)
                print("still", f"{t_val:.2f}s -> {out_p}", flush=True)

        elif mode == "clip":
            out_mp4 = Path(args[0])
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            a, b = float(args[1]), float(args[2])
            fps = 30
            f0, f1 = round(a * fps), round(b * fps)
            total_f = max(1, f1 - f0)

            ff_cmd = [
                FF, "-y", "-v", "error",
                "-f", "image2pipe", "-c:v", "mjpeg", "-r", str(fps), "-i", "-",
                "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-level", "4.2",
                "-threads", "3", "-crf", "15", "-maxrate", "18M", "-bufsize", "36M",
                "-pix_fmt", "yuv420p", "-r", str(fps), "-fps_mode", "cfr",
                str(out_mp4),
            ]
            ff = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE)
            t_start = time.time()
            try:
                for idx, i in enumerate(range(f0, f1), 1):
                    settle(i / fps)
                    buf = page.screenshot(type="jpeg", quality=97)
                    assert ff.stdin is not None
                    ff.stdin.write(buf)
                    if idx % 150 == 0 or idx == total_f:
                        elapsed = time.time() - t_start
                        spd = idx / max(elapsed, 0.01)
                        eta = (total_f - idx) / max(spd, 0.01)
                        print(f"[clip {out_mp4.name}] {idx}/{total_f} frames ({spd:.1f} fps, elapsed {elapsed:.0f}s, ETA {eta:.0f}s)", flush=True)
            finally:
                if ff.stdin:
                    ff.stdin.close()
                rc = ff.wait()
                if rc != 0:
                    raise RuntimeError(f"FFmpeg image2pipe 编码退出码异常: {rc}")
            print(f"CLIP_DONE {out_mp4} | {total_f} frames in {time.time() - t_start:.1f}s", flush=True)
        else:
            raise SystemExit(f"未知模式: {mode}")

        browser.close()


if __name__ == "__main__":
    main()
