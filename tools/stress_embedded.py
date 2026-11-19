# -*- coding: utf-8 -*-
"""压测：满上下文 + 长回复，监控显存峰值与引擎存活，找 OOM/驱动崩溃证据。"""
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import agent_gui as core  # noqa: E402

peak = {"v": 0}


def sampler():
    while not STOP["v"]:
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=5).stdout.strip().splitlines()[0]
            peak["v"] = max(peak["v"], int(out))
        except Exception:
            pass
        time.sleep(0.5)


STOP = {"v": False}
core.stop_embedded()
threading.Thread(target=sampler, daemon=True).start()
t0 = time.time()
base = core.start_embedded()
print(f"engine ready: {base} {time.time()-t0:.1f}s")

prompt = "这是压力测试，请用两三句话回应。" + "今天的风很轻。" * 400  # ≈5800 字
for i in range(3):
    t = time.time()
    out = core.embedded_chat([{"role": "system", "content": core.BRAIN_RULES},
                              {"role": "user", "content": prompt}], max_tokens=400)
    print(f"[{i+1}] {time.time()-t:.1f}s len={len(out)} peak_vram={peak['v']}MB")

alive = core._EMBEDDED.get("proc") and core._EMBEDDED["proc"].poll() is None
print("engine alive:", bool(alive), "| peak VRAM:", peak["v"], "MB / 8151 MB")
STOP["v"] = True
core.stop_embedded()

logp = os.path.join(core.ENGINE_DIR, "llama-server.log")
if os.path.exists(logp):
    txt = open(logp, encoding="utf-8", errors="replace").read()
    bad = [ln for ln in txt.splitlines() if re.search(r"out of memory|OOM|CUDA error|cublas|GGML_ASSERT|failed", ln, re.I)]
    print("--- 日志异常行 (最多 6 条) ---")
    for ln in bad[-6:]:
        print(ln[:160])
