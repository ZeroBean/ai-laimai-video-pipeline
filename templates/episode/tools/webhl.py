"""真网页原句高亮与就地中文替换截图（Playwright 跨平台原生版，无需 Node.js）：
用法：
  python tools/webhl.py <url或本地html路径> film/cuts/xxx.json [视口宽=760] [--nojs] [--hidefixed]
输出：
  素材/网页/web_<key>_zh.png 或 web_<key>.png（+ _clean.png 无高亮对照版）
  同时自动拷贝一份到 film/img/
"""
import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import CHROME, ROOT

os.chdir(ROOT)

AD_HIDE_CSS = (
    "[id*=cookie],[class*=cookie],[id*=consent],[class*=consent],[class*=paywall],"
    "[class*=newsletter],[class*=popup],[class*=modal],iframe,[id*=taboola],[class*=taboola],"
    "[id*=outbrain],[class*=outbrain],[class*=Ad_],[class*=ad-],[id^=ad],[class*=sponsor]"
    "{display:none!important}"
)


def _to_url(u: str) -> str:
    if u.startswith(("http://", "https://", "file://")):
        return u
    return Path(u).resolve().as_uri()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("cuts_json")
    ap.add_argument("width", nargs="?", type=int, default=760)
    ap.add_argument("dpr", nargs="?", type=float, default=0.0)
    ap.add_argument("--nojs", action="store_true", default=bool(os.environ.get("NOJS")))
    ap.add_argument("--hidefixed", action="store_true", default=bool(os.environ.get("HIDEFIXED")))
    args = ap.parse_args()

    cuts = json.loads(Path(args.cuts_json).read_text(encoding="utf-8"))
    W = args.width
    dpr = args.dpr if args.dpr > 0 else (1080.0 / W)
    out_dir = ROOT / "素材" / "网页"
    img_dir = ROOT / "film" / "img"
    out_dir.mkdir(parents=True, exist_ok=True)
    img_dir.mkdir(parents=True, exist_ok=True)

    zh_js_path = ROOT / "film" / "zhover.js"
    zh_js = zh_js_path.read_text(encoding="utf-8") if zh_js_path.is_file() else ""

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=CHROME,
            headless=True,
            args=["--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files"],
        )
        ctx = browser.new_context(
            viewport={"width": W, "height": 1400},
            device_scale_factor=dpr,
            timezone_id="Asia/Shanghai",
            java_script_enabled=not args.nojs,
        )
        page = ctx.new_page()
        page.goto(_to_url(args.url), wait_until="domcontentloaded", timeout=100000)
        time.sleep(float(os.environ.get("WAIT_SEC", "4.0")))

        if not args.nojs:
            page.evaluate("""() => {
                const pat = /^(accept|reject|only essential|refuse|agree|i accept|got it|同意|知道了|接受|展开Show Notes|展开全文)$/i;
                for (const b of document.querySelectorAll('a,button,div,span')) {
                    if (!pat.test(b.textContent.trim())) continue;
                    // 仅点击最内层命中节点，避免 div > span 嵌套重复触发导致展开后又收起
                    if ([...b.querySelectorAll('a,button,div,span')].some(ch => pat.test(ch.textContent.trim()))) continue;
                    try { b.click(); } catch (e) {}
                }
            }""")
        page.add_style_tag(content=AD_HIDE_CSS)
        time.sleep(0.8)

        if args.hidefixed:
            page.evaluate("""() => {
                for (const e of document.querySelectorAll('body *')) {
                    const s = getComputedStyle(e);
                    if (s.position === 'fixed' && e.getBoundingClientRect().height < 1500) e.style.display = 'none';
                }
            }""")

        for c in cuts:
            key = c["key"]
            page.evaluate("r => { window.__rep2 = r; }", c.get("rep2"))

            if c.get("zh"):
                if zh_js:
                    page.evaluate("code => { (0, eval)(code); }", zh_js)
                page.evaluate("() => document.querySelectorAll('.zh-over').forEach(e => e.remove())")
                if c.get("rep"):
                    page.evaluate("""rep => {
                        const w0 = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                        let q;
                        while ((q = w0.nextNode())) {
                            for (const [a, b] of rep) { if (q.textContent.trim() === a) q.textContent = b; }
                        }
                    }""", c["rep"])
                box = None
                cols = c.get("cols") or []
                for idx, ph_item in enumerate(c["ph"]):
                    zh_item = c["zh"][idx] if idx < len(c["zh"]) else None
                    if not zh_item:
                        continue
                    col_item = cols[idx] if idx < len(cols) else c.get("col")
                    r = page.evaluate("([a, b, cl]) => window.__zhOver(a, b, cl)", [ph_item, zh_item, col_item])
                    if r:
                        box = {"y0": min(box["y0"], r["y0"]), "y1": max(box["y1"], r["y1"])} if box else r
                    else:
                        print("MISS", key, idx, ph_item[:40])
                if not box:
                    continue
                time.sleep(0.3)
                cy = (box["y0"] + box["y1"]) / 2.0
                h = c.get("h") or round(W * 1.25)
                clip = {"x": 0, "y": max(0.0, cy - h * c.get("at", 0.5)), "width": W, "height": h}
                p_out = out_dir / f"web_{key}_zh.png"
                page.screenshot(path=str(p_out), clip=clip, full_page=True)
                shutil.copy2(p_out, img_dir / p_out.name)
                print("zh", key, round(cy), "->", p_out)
                continue

            # 行内 <mark class="hl"> 高亮或 zhin 替换模式
            box = page.evaluate("""([ph, col, zhin, rep, cols]) => {
                if (window.__rep2) {
                    for (const [a, b] of window.__rep2) {
                        const w1 = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                        let q;
                        while ((q = w1.nextNode())) {
                            const t = q.textContent.replace(/[‘’]/g, "'");
                            const i = t.indexOf(a);
                            if (i >= 0) { q.textContent = t.slice(0, i) + b + t.slice(i + a.length); break; }
                        }
                    }
                }
                if (rep) {
                    const w0 = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                    let q;
                    while ((q = w0.nextNode())) {
                        for (const [a, b] of rep) { if (q.textContent.trim() === a) q.textContent = b; }
                    }
                }
                document.querySelectorAll('mark.hl').forEach(m => m.replaceWith(...m.childNodes));
                const norm = s => s.replace(/[‘’]/g, "'").replace(/[“”]/g, '"').replace(/\\s+/g, ' ');
                let r = null;
                for (const [si, s] of ph.entries()) {
                    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                    let n;
                    while ((n = w.nextNode())) {
                        const t = norm(n.textContent), i = t.indexOf(norm(s));
                        if (i < 0 || !n.parentElement || !n.parentElement.offsetParent) continue;
                        const rg = document.createRange();
                        rg.setStart(n, i); rg.setEnd(n, i + s.length);
                        if (rg.getBoundingClientRect().width < 2) continue;
                        const m = document.createElement('mark');
                        m.className = 'hl';
                        const cc = (cols && cols[si]) || col;
                        m.style.cssText = `background:linear-gradient(transparent 8%,${cc} 8%,${cc} 92%,transparent 92%);color:#000;padding:0 2px;-webkit-box-decoration-break:clone;box-decoration-break:clone`;
                        rg.surroundContents(m);
                        if (zhin && zhin[si]) {
                            m.textContent = zhin[si];
                            m.style.fontFamily = "'Noto Sans CJK SC','Source Han Sans SC','Microsoft YaHei UI','Microsoft YaHei',sans-serif";
                            m.style.fontWeight = '700';
                        }
                        const bb = m.getBoundingClientRect();
                        const y = bb.top + scrollY;
                        r = r ? { y0: Math.min(r.y0, y), y1: Math.max(r.y1, y + bb.height) } : { y0: y, y1: y + bb.height };
                        break;
                    }
                }
                return r;
            }""", [c["ph"], c.get("col", "#B5F23A"), c.get("zhin"), c.get("rep"), c.get("cols")])

            if not box:
                print("MISS", key)
                continue
            page.evaluate("() => { const m = document.querySelector('mark.hl'); if (m) m.scrollIntoView({block: 'center'}); }")
            time.sleep(c.get("wait", 1.5))
            b2 = page.evaluate("""() => {
                let y0 = 1e9, y1 = -1e9;
                document.querySelectorAll('mark.hl').forEach(m => {
                    const bb = m.getBoundingClientRect();
                    y0 = Math.min(y0, bb.top + scrollY); y1 = Math.max(y1, bb.bottom + scrollY);
                });
                return { y0, y1 };
            }""")
            if b2["y1"] > b2["y0"]:
                box.update(b2)
            cy = (box["y0"] + box["y1"]) / 2.0
            h = c.get("h") or round(W * 1.25)
            clip = {"x": 0, "y": max(0.0, cy - h * c.get("at", 0.5)), "width": W, "height": h}
            suf = "_zh" if (c.get("zhin") or c.get("rep")) else ""
            p_out = out_dir / f"web_{key}{suf}.png"
            page.screenshot(path=str(p_out), clip=clip, full_page=True)
            shutil.copy2(p_out, img_dir / p_out.name)
            if not suf:
                page.evaluate("() => document.querySelectorAll('mark.hl').forEach(m => { m.style.background = 'transparent'; m.style.color = ''; })")
                p_clean = out_dir / f"web_{key}_clean.png"
                page.screenshot(path=str(p_clean), clip=clip, full_page=True)
                shutil.copy2(p_clean, img_dir / p_clean.name)
            print("ok", key, round(cy), "->", p_out)

        browser.close()


if __name__ == "__main__":
    main()
