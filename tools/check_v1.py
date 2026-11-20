# -*- coding: utf-8 -*-
"""验证：base + v1 LoRA 合并后能否复现现役 Aster:3B 的回答。

用法：
    python check_v1.py [--adapter <dir>] [--limit 3]
"""
import argparse
import json
import os
import sys

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE = r"D:\Aster_AI\models\qwen2.5-3b-instruct"
ADAPTER = r"D:\Aster_AI\train-out\aster-3b\adapter"
MEMORY = r"D:\Aster_AI\Aster_AI-code\aster_memory.json"
PROMPTS = ["你是谁", "Aster", "今天有点累", "晚安"]


def app_system():
    path = r"D:\office\_train\local_system.txt"
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    sys.path.insert(0, r"D:\office\AsterAI")
    import agent_gui as core
    with open(MEMORY, encoding="utf-8") as f:
        persona = json.load(f).get("persona", "")
    return core.AI_Agent._local_system(None, persona)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", default=ADAPTER)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=torch.bfloat16,
                                                 local_files_only=True, device_map="cuda")
    model = PeftModel.from_pretrained(model, args.adapter)
    model = model.merge_and_unload()
    model.eval()
    print("merged ok:", args.adapter, flush=True)

    sysm = app_system()
    prompts = PROMPTS[:args.limit] if args.limit else PROMPTS
    for q in prompts:
        msgs = [{"role": "system", "content": sysm}, {"role": "user", "content": q}]
        text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        ids = tok(text, return_tensors="pt").to("cuda")
        with torch.no_grad():
            out = model.generate(**ids, max_new_tokens=80, do_sample=False,
                                 temperature=None, top_p=None, top_k=None,
                                 pad_token_id=tok.eos_token_id)
        ans = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        print(f"=== {q}\n{ans}\n", flush=True)


if __name__ == "__main__":
    main()
