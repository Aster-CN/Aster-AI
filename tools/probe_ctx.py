# -*- coding: utf-8 -*-
"""上下文极限测量：在 4096 与 8192 两种 ctx 下二分出能塞进的字符数，并看显存代价。"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import agent_gui as core  # noqa: E402
import requests  # noqa: E402


def vram_used():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
        return out.splitlines()[0]
    except Exception as e:
        return f"n/a({e})"


def start_with_ctx(ctx):
    core.stop_embedded()
    exe, model = core.embedded_server_path(), core.embedded_model_path()
    port = core._pick_free_port()
    args = [exe, "-m", model, "-c", str(ctx), "-ngl", "99", "--host", "127.0.0.1",
            "--port", str(port), "--no-webui", "--jinja"]
    proc = subprocess.Popen(args, cwd=core.engine_cwd(), creationflags=subprocess.CREATE_NO_WINDOW,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    core._EMBEDDED.update(proc=proc, port=port, model=model)
    base = f"http://127.0.0.1:{port}/v1"
    for _ in range(180):
        try:
            if requests.get(f"http://127.0.0.1:{port}/health", timeout=2).status_code == 200:
                return base
        except Exception:
            pass
        time.sleep(1)
    return None


def fits(base, chars):
    body = {"messages": [{"role": "user", "content": "请只回一个字：" + "啊" * chars}],
            "temperature": 0.7, "max_tokens": 8, "stream": False}
    r = requests.post(f"{base}/chat/completions", json=body, timeout=(10, 120))
    return r.status_code == 200, r


def tokenize_count(base, text):
    for path in ("/tokenize", "/v1/tokenize"):
        try:
            r = requests.post(f"{base.rsplit('/v1', 1)[0]}{path}", json={"content": text}, timeout=20)
            if r.status_code == 200:
                return len(r.json().get("tokens", []))
        except Exception:
            pass
    return None


for ctx in (4096, 8192):
    t0 = time.time()
    base = start_with_ctx(ctx)
    print(f"\n=== ctx={ctx} 启动 {time.time()-t0:.1f}s, vram={vram_used()}MB")
    if not base:
        print("启动失败")
        continue
    fits(base, 200)  # 预热，吃掉首答 20s
    print("chars/token 抽样:", {n: tokenize_count(base, "啊" * n) for n in (100, 1000)})
    lo, hi = 500, 20000
    while lo + 50 < hi:
        mid = (lo + hi) // 2
        ok, _ = fits(base, mid)
        if ok:
            lo = mid
        else:
            hi = mid
    print(f"最大可容纳：约 {lo} 字（{hi} 字已失败）; 200ms 内可安全固定 {int(lo*0.8)} 字")
    print(f"峰值显存: {vram_used()}MB")
    core.stop_embedded()
