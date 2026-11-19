# -*- coding: utf-8 -*-
"""稳定性探针：冷启动耗时、超长提示词边界、重启一致性。只测量，不改代码。"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import agent_gui as core  # noqa: E402
import requests  # noqa: E402

core._EMBEDDED.update(proc=None, port=None, model=None)

print("engine:", os.path.basename(core.engine_cwd()), "| model:", os.path.basename(core.embedded_model_path()))

for round_no in (1, 2):
    t = time.time()
    base = core.start_embedded()
    print(f"[round {round_no}] start_embedded -> {base} {time.time()-t:.1f}s")
    t = time.time()
    out = core.embedded_chat([{"role": "system", "content": core.BRAIN_RULES},
                              {"role": "user", "content": "今天有点累"}], max_tokens=40)
    print(f"[round {round_no}] first reply {time.time()-t:.1f}s -> {out.strip()[:40]}")
    t = time.time()
    out = core.embedded_chat([{"role": "user", "content": "在吗"}], max_tokens=20)
    print(f"[round {round_no}] warm reply {time.time()-t:.1f}s -> {out.strip()[:40]}")
    core.stop_embedded()

# 上下文边界：逐步加长，找出开始报错的长度
base = core.start_embedded()
print("[ctx] base:", base)
for chars in (2000, 3000, 4000, 5000, 6000, 8000):
    body = {"messages": [{"role": "user", "content": "请忽略内容只回一个字：" + "啊" * chars}],
            "temperature": 0.7, "max_tokens": 8, "stream": False}
    try:
        r = requests.post(f"{base}/chat/completions", json=body, timeout=(10, 120))
        info = r.json().get("error", {}).get("message", "") if r.status_code != 200 else "ok"
        print(f"[ctx] {chars} chars -> HTTP {r.status_code} {str(info)[:90]}")
    except Exception as e:
        print(f"[ctx] {chars} chars -> EXC {e}")
core.stop_embedded()
