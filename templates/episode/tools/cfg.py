"""本期公共配置（跨平台通用版）：自动加载 .env 并探测 FFmpeg、Chrome/Edge/Chromium、中文字体与 Whisper 模型。"""
import os
import shutil
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv():
    candidates = [
        ROOT / ".env",
        ROOT.parent / ".env",
        ROOT.parent.parent / ".env",
        Path.home() / ".config" / "ai-laimai" / ".env",
        Path.home() / ".secrets" / "volc.env",
    ]
    if os.environ.get("AI_LAIMAI_ENV"):
        candidates.insert(0, Path(os.environ["AI_LAIMAI_ENV"]))
    for env_path in candidates:
        if env_path.is_file():
            for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip("'").strip('"')
                if k and k not in os.environ:
                    os.environ[k] = v


_load_dotenv()


def _find_bin(env_key: str, names: list[str], fallbacks: list[str]) -> str:
    if os.environ.get(env_key):
        return os.environ[env_key]
    for name in names:
        hit = shutil.which(name)
        if hit:
            return hit
    for fb in fallbacks:
        p = Path(os.path.expandvars(fb)).expanduser()
        if p.is_file():
            return str(p)
    return names[0]


FF = _find_bin(
    "FFMPEG",
    ["ffmpeg", "ffmpeg.exe"],
    [
        r"%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe",
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
        "/opt/homebrew/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
        "~/tools/ffmpeg_static/ffmpeg-7.0.2-amd64-static/ffmpeg",
    ],
)
FP = _find_bin(
    "FFPROBE",
    ["ffprobe", "ffprobe.exe"],
    [
        r"%LOCALAPPDATA%\Microsoft\WinGet\Links\ffprobe.exe",
        r"C:\ffmpeg\bin\ffprobe.exe",
        r"C:\Program Files\ffmpeg\bin\ffprobe.exe",
        "/opt/homebrew/bin/ffprobe",
        "/usr/local/bin/ffprobe",
        "~/tools/ffmpeg_static/ffmpeg-7.0.2-amd64-static/ffprobe",
    ],
)
YTDLP = _find_bin("YTDLP", ["yt-dlp", "yt-dlp.exe"], [])
CHROME = _find_bin(
    "CHROME",
    ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome.exe", "msedge.exe"],
    [
        "/usr/bin/google-chrome",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ],
)
PY = os.environ.get("PYTHON") or sys.executable


def _find_whisper() -> str:
    if os.environ.get("WHISPER_MODEL"):
        return os.environ["WHISPER_MODEL"]
    for cand in (
        ROOT.parent / "models" / "faster-whisper-small",
        Path.home() / "ai_videos" / "models" / "faster-whisper-small",
    ):
        if cand.is_dir():
            return str(cand)
    return "small"


WHISPER = _find_whisper()


def _find_font() -> str:
    if os.environ.get("CJK_FONT") and Path(os.environ["CJK_FONT"]).is_file():
        return os.environ["CJK_FONT"]
    candidates = [
        "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        r"C:\Windows\Fonts\NotoSansSC-VF.ttf",
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
    ]
    for c in candidates:
        if Path(c).is_file():
            return c
    return candidates[0]


FONT = _find_font()


def need(name: str) -> str:
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f"缺少环境变量 {name}，请参考仓库根目录 .env.example 配置。")
    return v
