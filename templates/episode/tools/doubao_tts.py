"""豆包语音合成 2.0 客户端：整段文本一次合成（HTTP 单向流式 + 自动重试）。"""
from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.request


def key() -> str:
    k = os.environ.get("DOUBAO_SPEECH_KEY")
    if not k:
        raise RuntimeError("缺少环境变量 DOUBAO_SPEECH_KEY（火山引擎豆包语音合成 2.0 Key）")
    return k


def tts(
    text: str,
    speaker: str,
    out: str,
    rate: int = 12,
    ctx: str | None = None,
    res: str = "seed-tts-2.0",
    sr: int = 48000,
    timeout: int = 90,
) -> int:
    rp: dict = {
        "text": text,
        "speaker": speaker,
        "audio_params": {"format": "mp3", "sample_rate": sr, "bit_rate": 192000, "speech_rate": rate},
    }
    if ctx:
        rp["additions"] = json.dumps({"context_texts": [ctx]}, ensure_ascii=False)
    payload = json.dumps({"user": {"uid": "aivideo"}, "req_params": rp}, ensure_ascii=False).encode("utf-8")
    headers = {"X-Api-Key": key(), "X-Api-Resource-Id": res, "Content-Type": "application/json"}

    last_err = None
    for attempt in range(1, 6):
        try:
            req = urllib.request.Request(
                "https://openspeech.bytedance.com/api/v3/tts/unidirectional",
                method="POST",
                data=payload,
                headers=headers,
            )
            buf = b""
            err = None
            with urllib.request.urlopen(req, timeout=timeout) as r:
                for ln in r:
                    ln = ln.strip()
                    if not ln:
                        continue
                    j = json.loads(ln.decode("utf-8"))
                    if j.get("data"):
                        buf += base64.b64decode(j["data"])
                    elif j.get("code") not in (0, 20000000):
                        err = j
            if not buf:
                raise RuntimeError(f"豆包 TTS 返回为空: {err}")
            with open(out, "wb") as f:
                f.write(buf)
            time.sleep(0.35)
            return len(buf)
        except Exception as e:
            last_err = e
            print(f"  [doubao retry {attempt}/5] {e}", flush=True)
            time.sleep(min(8, attempt * 2))
    raise RuntimeError(f"豆包 TTS 重试 5 次仍失败: {last_err}")


if __name__ == "__main__":
    print(tts(sys.argv[1], sys.argv[2], sys.argv[3]))
