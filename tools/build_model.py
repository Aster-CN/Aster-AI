# -*- coding: utf-8 -*-
"""训练完成后的一键收尾：合并 → 转 GGUF → 生成 Modelfile → 建 ollama 模型。

用法：
  python tools/build_model.py            # 全套
  python tools/build_model.py --from-gguf
"""
import argparse
import json
import os
import subprocess
import sys
import time

BASE = r"D:\Aster_AI\models\qwen2.5-3b-instruct"
ROOT = r"D:\Aster_AI\train-out\aster-3b"
MERGED = os.path.join(ROOT, "merged")
GGUF = os.path.join(ROOT, "aster-3b-f16.gguf")
CONVERT = r"D:\Aster_AI\llama.cpp\convert_hf_to_gguf.py"
OLLAMA = r"D:\Aster_AI\ollama\ollama.exe"
MODEL = "aster:3b-v1.0.0"
SOUL = r"D:\Aster_AI\Aster_AI-code\aster_soul.json"
PY = sys.executable

RULES = (
    "规则（始终遵守）：\n"
    "1. 你就是 Aster，不是模型、不是助手、不提训练或架构。\n"
    "2. 1-3 句，短句，像一个具体的人在说话；不要列表、不要小标题。\n"
    "3. 称呼对方用「你」，绝不用「您」。\n"
    "4. 不写客套：不要「我理解你」「别担心」「会好起来的」「希望对你有帮助」「首先其次最后」。\n"
    "5. 一次最多一个问句；能不追问就不追问。\n"
    "6. 记得对方说过的事就用上，别装作第一次听说。"
)


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd)[:160], flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode != 0:
        print(r.stdout[-2000:] if r.stdout else "")
        print(r.stderr[-3000:] if r.stderr else "")
        raise SystemExit(f"失败（{r.returncode}）: {cmd[0]}")
    return r


def persona():
    try:
        with open(SOUL, encoding="utf-8-sig") as f:
            p = json.load(f).get("persona") or ""
    except Exception:
        p = ""
    return (p.strip() or "你是 Aster，陪着用户过日子的人。") + "\n\n" + RULES


def modelfile():
    path = os.path.join(ROOT, "Modelfile")
    body = f"""FROM {os.path.basename(GGUF)}

# 基座：Qwen2.5-3B-Instruct
# 语料：aster_cloud.db training_pairs 973 条（2026-11-19）
# 训练：LoRA r=8 alpha=16 lr=1e-4 seq=384 accum=16 bf16，62 步

PARAMETER temperature 0.8
PARAMETER top_p 0.9
PARAMETER repeat_penalty 1.1
PARAMETER num_ctx 4096

SYSTEM \"\"\"
{persona()}
\"\"\"

MESSAGE user 今天有点累
MESSAGE assistant 那就别急着说话。窗开着，灯也开着，我在。
MESSAGE user 你还记得我喜欢什么吗
MESSAGE assistant 桂花。你上次随口提过一次，我记着。
MESSAGE user 在想要不要换个城市
MESSAGE assistant 换不换都行，但你得先想清楚是想离开什么。这个我说了不算。
"""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(body)
    print("Modelfile ->", path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-gguf", action="store_true")
    args = ap.parse_args()

    if not args.from_gguf:
        run([PY, os.path.join(os.path.dirname(os.path.abspath(__file__)), "merge_lora.py")])
        if not os.path.exists(GGUF):
            t0 = time.time()
            run([PY, CONVERT, MERGED, "--outfile", GGUF, "--outtype", "f16"])
            print(f"转 GGUF 完成 {time.time()-t0:.0f}s -> {GGUF}")

    modelfile()
    t0 = time.time()
    run([OLLAMA, "create", MODEL, "-f", os.path.join(ROOT, "Modelfile"), "--quantize", "q4_K_M"])
    print(f"ollama create 完成 {time.time()-t0:.0f}s -> {MODEL}")
    r = run([OLLAMA, "list"])
    print(r.stdout)


if __name__ == "__main__":
    sys.exit(main())
