# -*- coding: utf-8 -*-
"""把二次蒸馏的 merged 模型转成 GGUF：f16 转换 + q4_k_m 量化。

用法：
    python make_gguf.py --merged <dir> --out <out_dir> [--name aster-3b-v1.1.0]
"""
import argparse
import os
import subprocess
import sys

CONVERT = r"D:\Aster_AI\llama.cpp\convert_hf_to_gguf.py"
QUANTIZE = r"D:\Aster_AI\Aster_AI-code\engine\llama-quantize.exe"
PY = r"D:\Aster_AI\train-venv\Scripts\python.exe"


def run(cmd, cwd=None):
    print(">", " ".join(cmd), flush=True)
    p = subprocess.run(cmd, cwd=cwd)
    if p.returncode != 0:
        raise SystemExit(f"失败（{p.returncode}）：{cmd[0]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--merged", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", default="aster-3b-next")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    f16 = os.path.join(args.out, f"{args.name}-f16.gguf")
    q4 = os.path.join(args.out, f"{args.name}.q4_K_M.gguf")

    run([PY, CONVERT, args.merged, "--outfile", f16, "--outtype", "f16"])
    run([QUANTIZE, f16, q4, "Q4_K_M"])
    for p in (f16, q4):
        print(os.path.basename(p), round(os.path.getsize(p) / 1024 ** 3, 2), "GB")
    print("输出:", q4)


if __name__ == "__main__":
    sys.exit(main())
