"""官方发布页/报告页头图截取（Playwright 跨平台原生版）：
用法: python tools/shot_page.py <url> 素材/海报/xxx.png [宽=1280] [高=1500]
"""
import os
import shutil
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import CHROME, ROOT

os.chdir(ROOT)


def main():
    url = sys.argv[1]
    out = Path(sys.argv[2])
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 1280
    h = int(sys.argv[4]) if len(sys.argv) > 4 else 1500
    out.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu", "--hide-scrollbars"])
        page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1.5)
        resp = None
        try:
            resp = page.goto(url, wait_until="domcontentloaded", timeout=90000)
        except Exception as e:
            print("WARN goto:", e)
        time.sleep(float(os.environ.get("WAIT_SEC", "5.0")))
        page.evaluate("""() => {
            for (const b of document.querySelectorAll('a,button')) {
                if (/^(accept|agree|got it|同意|知道了|接受)/i.test(b.textContent.trim())) { try { b.click(); } catch (e) {} }
            }
            for (const e of document.querySelectorAll('body *')) {
                const s = getComputedStyle(e);
                if (s.position === 'fixed' && e.getBoundingClientRect().height < 500 && e.getBoundingClientRect().top > 60) e.style.display = 'none';
            }
        }""")
        time.sleep(0.6)
        page.screenshot(path=str(out))
        img_dir = ROOT / "film" / "img"
        if img_dir.is_dir():
            shutil.copy2(out, img_dir / out.name)
        print(resp.status if resp else "NA", out, page.title())
        browser.close()


if __name__ == "__main__":
    main()
