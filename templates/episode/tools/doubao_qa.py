"""真模型问答实测存档（火山方舟 ARK_API_KEY）：当片中需要展示大模型/小模型回答时，用真实调用代替编造。
用法: python tools/doubao_qa.py <师傅模型endpoint> <小模型endpoint> ["自定义问题"]
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cfg import ROOT, need

os.chdir(ROOT)


def chat(model: str, messages: list[dict]):
    req = urllib.request.Request(
        "https://ark.cn-beijing.volces.com/api/v3/chat/completions",
        json.dumps({"model": model, "messages": messages, "thinking": {"type": "disabled"}}, ensure_ascii=False).encode("utf-8"),
        {"Content-Type": "application/json", "Authorization": "Bearer " + need("ARK_API_KEY")},
    )
    d = json.loads(urllib.request.urlopen(req, timeout=300).read().decode("utf-8"))
    return d["choices"][0]["message"]["content"], d.get("model")


def main():
    q = sys.argv[3] if len(sys.argv) > 3 else "一个水池，单开进水管 3 小时能注满，单开出水管 5 小时能放完。两个管子同时打开，几小时能注满？请用三四句话讲清楚。"
    out_dir = Path("资料/豆包实测")
    out_dir.mkdir(parents=True, exist_ok=True)
    for tag, m in [("师傅", sys.argv[1]), ("小模型", sys.argv[2])]:
        msgs = [{"role": "user", "content": q}]
        reply, used_model = chat(m, msgs)
        p = out_dir / f"{tag}.json"
        p.write_text(json.dumps({"time": time.strftime("%F %T"), "model": used_model, "messages": msgs, "reply": reply}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(tag, used_model, "->", p, "\n", reply, "\n")


if __name__ == "__main__":
    main()
