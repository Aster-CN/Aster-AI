# -*- coding: utf-8 -*-
"""小样 LoRA：验证 985 条语料的格式与训练/推理链路能否跑通。

用法：
  python tools/train_smoke.py --base D:\Aster_AI\models\qwen2.5-0.5b-instruct --steps 60
"""
import argparse
import json
import os
import sys
import time

import torch
from datasets import Dataset
from peft import LoraConfig, get_peft_model
from transformers import (AutoModelForCausalLM, AutoTokenizer, DataCollatorForSeq2Seq,
                          Trainer, TrainingArguments)

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(r"D:\Aster_AI\Aster_AI-code", "training_data.jsonl")


def load_rows(path, limit=0):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
            if limit and len(rows) >= limit:
                break
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", default=r"D:\Aster_AI\train-out\smoke-0.5b")
    ap.add_argument("--steps", type=int, default=60)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--lr", type=float, default=2e-4)
    args = ap.parse_args()

    rows = load_rows(DATA, args.limit)
    print(f"样本 {len(rows)} 条，基座 {args.base}")
    tok = AutoTokenizer.from_pretrained(args.base, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    def encode(row):
        msgs = row["messages"]
        prompt = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
        full = tok.apply_chat_template(msgs, tokenize=False)
        p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
        f_ids = tok(full, add_special_tokens=False)["input_ids"][:512]
        labels = [-100] * min(len(p_ids), len(f_ids)) + f_ids[len(p_ids):]
        return {"input_ids": f_ids, "attention_mask": [1] * len(f_ids),
                "labels": labels[:len(f_ids)]}

    ds = Dataset.from_list([encode(r) for r in rows])
    model = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.bfloat16,
                                                 trust_remote_code=True)
    model.gradient_checkpointing_enable()
    cfg = LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05, bias="none",
                     task_type="CAUSAL_LM",
                     target_modules=["q_proj", "k_proj", "v_proj", "o_proj"])
    model = get_peft_model(model, cfg)
    model.print_trainable_parameters()

    targs = TrainingArguments(
        output_dir=args.out, per_device_train_batch_size=1, gradient_accumulation_steps=8,
        max_steps=args.steps, learning_rate=args.lr, logging_steps=10, save_steps=0,
        bf16=True, report_to=[], remove_unused_columns=False, optim="adamw_torch",
    )
    tr = Trainer(model=model, args=targs, train_dataset=ds,
                 data_collator=DataCollatorForSeq2Seq(tok, padding=True))
    t0 = time.time()
    tr.train()
    print(f"训练完成，用时 {time.time()-t0:.0f}s")
    model.save_pretrained(args.out)
    tok.save_pretrained(args.out)
    print("adapter ->", args.out)

    # 推理冒烟
    model.eval()
    for q in ("今天有点累", "你还记得我喜欢什么吗", "在想要不要换个城市"):
        msgs = [{"role": "system", "content": "你是 Aster，一个陪着用户过日子的 AI。"},
                {"role": "user", "content": q}]
        ids = tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt").to(model.device)
        with torch.no_grad():
            out = model.generate(ids, max_new_tokens=48, do_sample=True, temperature=0.8,
                                 top_p=0.9, pad_token_id=tok.pad_token_id)
        print("星:", q)
        print("Aster:", tok.decode(out[0][ids.shape[1]:], skip_special_tokens=True).strip())
    print("SMOKE OK")


if __name__ == "__main__":
    sys.exit(main())
