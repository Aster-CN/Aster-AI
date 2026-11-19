# -*- coding: utf-8 -*-
"""把 LoRA adapter 合回基座，存一份 fp16 模型供转 GGUF。"""
import os
import sys

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE = r"D:\Aster_AI\models\qwen2.5-3b-instruct"
ADAPTER = r"D:\Aster_AI\train-out\aster-3b\adapter"
MERGED = r"D:\Aster_AI\train-out\aster-3b\merged"


def main():
    print("加载基座…", flush=True)
    model = AutoModelForCausalLM.from_pretrained(
        BASE, torch_dtype=torch.float16, trust_remote_code=True,
        low_cpu_mem_usage=True, device_map="cpu")
    print("合并 adapter…", flush=True)
    model = PeftModel.from_pretrained(model, ADAPTER)
    model = model.merge_and_unload()
    os.makedirs(MERGED, exist_ok=True)
    model.save_pretrained(MERGED, safe_serialization=True, max_shard_size="2GB")
    AutoTokenizer.from_pretrained(ADAPTER).save_pretrained(MERGED)
    print("MERGED OK ->", MERGED)


if __name__ == "__main__":
    sys.exit(main())
