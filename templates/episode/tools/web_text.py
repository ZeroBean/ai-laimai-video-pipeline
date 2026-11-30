"""读取动态网页渲染后正文 / 手机视口整页长截图（原 gettext.mjs + peek.mjs 合一版）：
用法:
  python tools/web_text.py <url> [最大字数=4000]
  python tools/web_text.py <url> --peek out_mobile.png
"""
import argparse
import os
import sys
import time
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import CHROME, ROOT

os.chdir(ROOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("limit", nargs="?", type=int, default=4000)
    ap.add_argument("--peek", help="输出手机视口整页截图路径")
    args = ap.parse_args()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox", "--disable-gpu", "--hide-scrollbars"])
        if args.peek:
            ctx = browser.new_context(
                viewport={"width": 430, "height": 932},
                device_scale_factor=2,
                user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
            )
            page = ctx.new_page()
            page.goto(args.url, wait_until="domcontentloaded", timeout=90000)
            time.sleep(3.5)
            page.screenshot(path=args.peek, full_page=True)
            print("PEEK_DONE", args.peek, "scrollHeight=", page.evaluate("() => document.body.scrollHeight"))
        else:
            page = browser.new_page()
            resp = page.goto(args.url, wait_until="domcontentloaded", timeout=90000)
            time.sleep(2.5)
            print("STATUS", resp.status if resp else "NA")
            txt = page.evaluate("() => document.body.innerText")
            print(txt[: args.limit])
        browser.close()


if __name__ == "__main__":
    main()
