"""5 秒跨平台冒烟自检：验证 Python 3.10+ 依赖、FFmpeg、系统 Chrome/Edge/Chromium 无头 1080x1920 渲染与配音配置。"""
from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

REPO_ROOT = Path(__file__).resolve().parent
REQUIRED_MODS = [
    "playwright",
    "pypinyin",
    "PIL",
    "numpy",
    "edge_tts",
    "faster_whisper",
]


def load_env() -> dict[str, str]:
    candidates = [REPO_ROOT / ".env", Path.home() / ".config" / "ai-laimai" / ".env"]
    if os.environ.get("AI_LAIMAI_ENV"):
        candidates.insert(0, Path(os.environ["AI_LAIMAI_ENV"]))
    data: dict[str, str] = {}
    for env_p in candidates:
        if env_p.is_file():
            for raw in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                data[k.strip()] = v.strip().strip("'").strip('"')
    return data


def find_bin(env_map: dict[str, str], env_key: str, names: list[str], fallbacks: list[str]) -> str | None:
    cand = env_map.get(env_key) or os.environ.get(env_key)
    if cand and Path(cand).is_file():
        return cand
    for n in names:
        hit = shutil.which(n)
        if hit:
            return hit
    for fb in fallbacks:
        p = Path(os.path.expandvars(fb)).expanduser()
        if p.is_file():
            return str(p)
    return None


def main():
    print("=== 「AI来龙去脉」跨平台视频管线环境自检 ===")
    print(f"[1/4] Python: {sys.executable} ({sys.version.split()[0]})")
    if "WindowsApps" in sys.executable:
        raise SystemExit("[FAIL] 当前运行的是 WindowsApps 商店存根，请改用真实 Python 3.10+ 解释器。")

    missing = []
    for mod in REQUIRED_MODS:
        try:
            importlib.import_module(mod)
        except Exception as e:
            missing.append(f"{mod} ({e})")
    if missing:
        raise SystemExit("[FAIL] 缺少 Python 依赖: " + ", ".join(missing))
    print(f"[2/4] Python 依赖检查通过 ({len(REQUIRED_MODS)} 个核心包已就绪)")

    env_map = load_env()
    ff = find_bin(
        env_map, "FFMPEG", ["ffmpeg", "ffmpeg.exe"],
        [
            r"%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe",
            r"C:\ffmpeg\bin\ffmpeg.exe",
            r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
            "/opt/homebrew/bin/ffmpeg",
            "/usr/local/bin/ffmpeg",
        ],
    )
    if not ff:
        raise SystemExit("[FAIL] 未找到 FFmpeg，请安装 FFmpeg 并加入 PATH。")
    ver = subprocess.run([ff, "-version"], capture_output=True, text=True, check=True).stdout.splitlines()[0]
    print(f"[3/4] FFmpeg 就绪: {ver}")

    chrome = find_bin(
        env_map, "CHROME", ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome.exe", "msedge.exe"],
        [
            "/usr/bin/google-chrome",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ],
    )
    if not chrome:
        raise SystemExit("[FAIL] 未找到 Google Chrome / Edge / Chromium。")

    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory() as td:
        shot = Path(td) / "smoke.jpg"
        with sync_playwright() as pw:
            b = pw.chromium.launch(
                executable_path=chrome,
                headless=True,
                args=["--no-sandbox", "--disable-gpu", "--hide-scrollbars"],
            )
            page = b.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            page.set_content(
                "<html><body style='margin:0;width:1080px;height:1920px;background:#E8EDF2;"
                "display:flex;align-items:center;justify-content:center;"
                "font:900 72px sans-serif;color:#14171A;'>AI来龙去脉 · 渲染就绪</body></html>"
            )
            page.screenshot(path=str(shot), type="jpeg", quality=90)
            b.close()
        sz = shot.stat().st_size
        if sz < 5000:
            raise SystemExit(f"[FAIL] 截图文件异常过小: {sz} bytes")
    has_key = bool(env_map.get("DOUBAO_SPEECH_KEY") or os.environ.get("DOUBAO_SPEECH_KEY"))
    print(f"[4/4] Playwright 无头渲染 1080x1920 通过 ({Path(chrome).name}, {sz} bytes) | 豆包 2.0 Key: {'已配置' if has_key else '未配置（自动回退 Edge-TTS / 本地语音）'}")
    print("\nALL_CHECK_PASS")


if __name__ == "__main__":
    main()
