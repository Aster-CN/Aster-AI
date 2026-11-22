"""把 LoRA 适配器合并进底座，输出一个完整 HF 目录（bf16）。

用法：
    python merge_lora.py --base <hf-dir> --adapter <lora-dir> --out <hf-dir>
"""

import argparse
import io
import json
import os
import shutil

import torch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel

    print("加载底座（CPU/bf16）…", flush=True)
    model = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.bfloat16,
                                                 device_map=None, low_cpu_mem_usage=True)
    print("合并 LoRA …", flush=True)
    model = PeftModel.from_pretrained(model, args.adapter)
    model = model.merge_and_unload()
    model.eval()

    os.makedirs(args.out, exist_ok=True)
    print("保存 …", flush=True)
    model.save_pretrained(args.out, safe_serialization=True, max_shard_size="4GB")
    tok = AutoTokenizer.from_pretrained(args.base)
    tok.save_pretrained(args.out)
    for name in ("config.json", "generation_config.json"):
        src = os.path.join(args.base, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(args.out, name))
    print("完成 →", args.out)


if __name__ == "__main__":
    main()
