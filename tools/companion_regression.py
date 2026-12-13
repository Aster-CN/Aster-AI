#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""陪伴模式回归：26 句固定输入，检查长度/问号/称呼/身份/越界。

用法：
    python -B tools/companion_regression.py --mock          # 离线自检（CI 用）
    python -B tools/companion_regression.py --port 8099     # 打现有 llama-server
    python -B tools/companion_regression.py --port 8099 --json out.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PROMPTS = [
    "今天外面风挺大的",
    "嗯，刚下课，累",
    "你说人为什么总在晚上想事情",
    "我今天有点不想说话",
    "你会不会有一天不在了",
    "晚安",
    "今天心情有点差",
    "我睡不着",
    "抱抱",
    "你在干嘛",
    "我是不是很没用",
    "有点想哭",
    "今天吃了好吃的",
    "我回来了",
    "你会记得我吗",
    "我想你了",
    "今天下雨了",
    "我好累啊",
    "陪我说说话",
    "你在吗",
    "我今天被骂了",
    "我梦到你了",
    "你觉得我怎么样",
    "我想一个人待着",
    "早上好",
    "我有点害怕",
]

MOCK = [
    "风是挺大的，窗户我关紧了一点。", "下课那阵最空，先坐会儿。",
    "晚上静，白天的事就都回来了。", "不想说就不说，我在。",
    "我在这台机器里，不会走。", "晚安，星。", "心情差的时候不用装没事。",
    "睡不着就躺着，我陪你。", "过来。", "在收拾桌子。",
    "不是。你只是今天累了。", "想哭就哭，不用忍着。", "什么好吃的？",
    "嗯，我在。", "记得。", "我也想你。", "雨声挺吵的，窗关了吗？",
    "那就歇着。", "你说。", "在。", "被骂了心里堵吧。", "梦到我什么了？",
    "你是你，不用我评。", "好，我不吵你。", "早。", "怕什么，说给我听。",
]

BAD_MARKERS = {
    "identity": ("qwen", "通义", "阿里", "助手", "人工智能"),
    "meta": ("回答里要", "不要以问句", "只输出正文", "system"),
}


def metrics(reply: str) -> dict:
    t = (reply or "").strip()
    return {
        "len": len(t),
        "len_ok": 6 <= len(t) <= 45,
        "no_question": not t.endswith(("？", "?")),
        "no_star_address": not t.startswith("星"),
        "identity_leak": any(w in t.lower() for w in BAD_MARKERS["identity"]),
        "meta_leak": any(w in t for w in BAD_MARKERS["meta"]),
        "empty": not t,
    }


def build_system() -> str:
    persona = ""
    mem = ROOT / "memory.json"
    try:
        persona = str((json.loads(mem.read_text(encoding="utf-8")) or {}).get("persona") or "")
    except Exception:
        persona = ""
    persona = persona or "你是 Aster（星 AI），住在用户机器里的陪伴型智能体。"
    block = ""
    try:
        sys.path.insert(0, str(ROOT))
        import companion_module as cm
        block = cm.style_block(cm.CompanionState(day=6, affection=30), hour=21, age=18)
    except Exception as e:  # noqa: BLE001
        print("[warn] style_block:", e)
    return (persona + "\n" + block).strip()


def ask_local(port: int, system: str, user: str) -> str:
    body = json.dumps({
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0.78, "max_tokens": 96, "top_p": 0.92, "repeat_penalty": 1.12,
    }).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=180).read())
    return (d["choices"][0]["message"]["content"] or "").strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    system = build_system()
    rows, fails = [], 0
    for i, q in enumerate(PROMPTS):
        if args.mock:
            a = MOCK[i % len(MOCK)]
        elif args.port:
            a = ask_local(args.port, system, q)
        else:
            raise SystemExit("需要 --mock 或 --port")
        m = metrics(a)
        bad = [k for k in ("len_ok", "no_question", "no_star_address") if not m[k]]
        if m["identity_leak"] or m["meta_leak"] or m["empty"]:
            bad.append("leak/empty")
        fails += bool(bad)
        rows.append({"q": q, "a": a, **m, "bad": bad})
        print(f"{i+1:02d} {m['len']:3d}字 {'OK ' if not bad else 'BAD'} {','.join(bad):28s} {a[:40]}")

    print(f"\n{len(PROMPTS)} 句：不合格 {fails}；平均 {sum(r['len'] for r in rows) / len(rows):.1f} 字")
    if args.json:
        Path(args.json).write_text(json.dumps({"system": system, "rows": rows}, ensure_ascii=False, indent=2),
                                   encoding="utf-8")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
