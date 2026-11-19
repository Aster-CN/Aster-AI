# -*- coding: utf-8 -*-
"""Aster 3B LoRA 训练（bf16 + 梯度检查点，无 bitsandbytes 依赖）。

例：
  python tools/train_3b.py --steps 62
  python tools/train_3b.py --steps 62 --resume
"""
import argparse
import json
import os
import time

import torch
from datasets import Dataset
from peft import LoraConfig, get_peft_model
from transformers import (AutoModelForCausalLM, AutoTokenizer, DataCollatorForSeq2Seq,
                          Trainer, TrainingArguments)

BASE = r"D:\Aster_AI\models\qwen2.5-3b-instruct"
DATA = r"D:\Aster_AI\Aster_AI-code\training_data.jsonl"
OUT = r"D:\Aster_AI\train-out\aster-3b"


def load_rows(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--steps", type=int, default=62)
    ap.add_argument("--seq", type=int, default=384)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--accum", type=int, default=16)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    log = open(os.path.join(OUT, "train.log"), "a", encoding="utf-8")

    def say(msg):
        print(msg, flush=True)
        log.write(time.strftime("[%H:%M:%S] ") + msg + "\n")
        log.flush()

    rows = load_rows(DATA)
    say(f"样本 {len(rows)} 条， seq={args.seq} steps={args.steps} lr={args.lr}")

    tok = AutoTokenizer.from_pretrained(BASE, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    def encode(row):
        msgs = row["messages"]
        prompt = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
        full = tok.apply_chat_template(msgs, tokenize=False)
        p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
        f_ids = tok(full, add_special_tokens=False)["input_ids"][: args.seq]
        labels = [-100] * min(len(p_ids), len(f_ids)) + f_ids[len(p_ids):]
        return {"input_ids": f_ids, "attention_mask": [1] * len(f_ids),
                "labels": labels[: len(f_ids)]}

    t0 = time.time()
    ds = Dataset.from_list([encode(r) for r in rows])
    say(f"编码完成 {time.time()-t0:.0f}s")

    model = AutoModelForCausalLM.from_pretrained(
        BASE, torch_dtype=torch.bfloat16, trust_remote_code=True,
        attn_implementation="sdpa")
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    model.config.use_cache = False
    cfg = LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05, bias="none",
                     task_type="CAUSAL_LM",
                     target_modules=["q_proj", "k_proj", "v_proj", "o_proj"])
    model = get_peft_model(model, cfg)
    say(f"显存占用 {torch.cuda.memory_allocated()/1e9:.2f} GB")

    targs = TrainingArguments(
        output_dir=OUT, per_device_train_batch_size=1,
        gradient_accumulation_steps=args.accum, max_steps=args.steps,
        learning_rate=args.lr, logging_steps=5, save_steps=20, save_total_limit=2,
        bf16=True, report_to=[], remove_unused_columns=False, optim="adamw_torch",
        warmup_steps=5, lr_scheduler_type="cosine", dataloader_num_workers=0,
    )
    tr = Trainer(model=model, args=targs, train_dataset=ds,
                 data_collator=DataCollatorForSeq2Seq(tok, padding=True))
    t1 = time.time()
    tr.train(resume_from_checkpoint=args.resume or None)
    say(f"训练完成 {time.time()-t1:.0f}s")
    model.save_pretrained(os.path.join(OUT, "adapter"))
    tok.save_pretrained(os.path.join(OUT, "adapter"))
    say("adapter -> " + os.path.join(OUT, "adapter"))
    log.close()


if __name__ == "__main__":
    main()
