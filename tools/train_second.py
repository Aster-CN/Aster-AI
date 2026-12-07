# -*- coding: utf-8 -*-
"""Aster:3B 二次蒸馏：LoRA SFT（bf16，无需 unsloth/trl）。

输出：
    <out>/adapter/         LoRA 适配器
    <out>/merged/          合并后的 HF 模型（fp16 safetensors）

用法（在 train-venv 里跑）：
    python train_second.py --data <jsonl> --out <dir> [--steps N] [--seq 384]
"""
import argparse
import io
import json
import os
import sys

import torch
from datasets import Dataset
from peft import LoraConfig, get_peft_model
from transformers import (AutoModelForCausalLM, AutoTokenizer, Trainer,
                          TrainingArguments)

BASE = os.environ.get("ASTER_BASE", "Qwen/Qwen2.5-3B-Instruct")


def read_rows(path):
    rows = []
    with io.open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line)["messages"])
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seq", type=int, default=384)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--accum", type=int, default=16)
    ap.add_argument("--steps", type=int, default=0, help="只跑 N 步（0=跑满），用于试跑")
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--init-lora", default="", help="先把已有 LoRA 并进底座（基于现役模型继续训）")
    ap.add_argument("--targets", default="q_proj,v_proj",
                    help="LoRA 挂载的模块，逗号分隔；扩层模型建议全挂")
    ap.add_argument("--r", type=int, default=8, help="LoRA rank（alpha 取 2r）")
    ap.add_argument("--save-every", type=int, default=0, help="每 N 步存一次断点（0=不存）")
    ap.add_argument("--limit-steps", type=int, default=0, help="只跑 N 步（冒烟用，0=不限）")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    print("底座:", args.base, flush=True)
    tok = AutoTokenizer.from_pretrained(args.base, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        args.base, torch_dtype=torch.bfloat16, local_files_only=True)
    model.config.use_cache = False
    model.gradient_checkpointing_enable()

    if args.init_lora:
        from peft import PeftModel
        print("并入现役 LoRA:", args.init_lora, flush=True)
        model = PeftModel.from_pretrained(model, args.init_lora)
        model = model.merge_and_unload()

    cfg = LoraConfig(task_type="CAUSAL_LM", r=args.r, lora_alpha=2 * args.r,
                     target_modules=[t.strip() for t in args.targets.split(",") if t.strip()],
                     lora_dropout=0.05, bias="none")
    model = get_peft_model(model, cfg)
    model.print_trainable_parameters()

    rows = read_rows(args.data)
    print("样本:", len(rows), flush=True)

    def encode(msgs):
        full = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
        prefix = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
        ids = tok(full, truncation=True, max_length=args.seq)["input_ids"]
        cut = len(tok(prefix, truncation=True, max_length=args.seq)["input_ids"])
        labels = [-100] * min(cut, len(ids)) + ids[min(cut, len(ids)):]
        return {"input_ids": ids, "labels": labels, "attention_mask": [1] * len(ids)}

    data = []
    dropped = 0
    for m in rows:
        e = encode(m)
        if len(e["input_ids"]) < 12 or all(x == -100 for x in e["labels"]):
            dropped += 1
            continue
        data.append(e)
    print("可用样本:", len(data), "丢弃:", dropped, flush=True)
    ds = Dataset.from_list(data)

    def collate(batch):
        width = max(len(b["input_ids"]) for b in batch)
        pad = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
        out = {"input_ids": [], "labels": [], "attention_mask": []}
        for b in batch:
            n = width - len(b["input_ids"])
            out["input_ids"].append(b["input_ids"] + [pad] * n)
            out["labels"].append(b["labels"] + [-100] * n)
            out["attention_mask"].append(b["attention_mask"] + [0] * n)
        return {k: torch.tensor(v, dtype=torch.long) for k, v in out.items()}

    targs = TrainingArguments(
        output_dir=os.path.join(args.out, "_ckpt"),
        per_device_train_batch_size=1,
        gradient_accumulation_steps=args.accum,
        num_train_epochs=args.epochs,
        max_steps=(args.limit_steps if args.limit_steps else (args.steps if args.steps else -1)),
        learning_rate=args.lr,
        logging_steps=1 if (args.steps or args.limit_steps) else 10,
        save_strategy=("steps" if args.save_every else "no"),
        save_steps=(args.save_every or 500),
        save_total_limit=1,
        bf16=True,
        gradient_checkpointing=True,
        report_to=[],
        remove_unused_columns=False,
        dataloader_num_workers=0,
        optim="adamw_torch",
        warmup_steps=2,
        lr_scheduler_type="cosine",
    )

    trainer = Trainer(model=model, args=targs, train_dataset=ds, data_collator=collate)
    ckpt_root = os.path.join(args.out, "_ckpt")
    resume = any(n.startswith("checkpoint-") for n in os.listdir(ckpt_root)) if os.path.isdir(ckpt_root) else False
    print("resume:", resume, flush=True)
    trainer.train(resume_from_checkpoint=resume)

    # peft 保存时会尝试写 model card，缺 Jinja2 会抛 ImportError；这里绕过
    try:
        import peft.peft_model as _pm
        _pm.create_or_update_model_card = lambda *a, **k: None
    except Exception:
        pass

    adapter = os.path.join(args.out, "adapter")
    model.save_pretrained(adapter)
    tok.save_pretrained(adapter)
    print("adapter ->", adapter, flush=True)

    if not args.steps:
        merged = os.path.join(args.out, "merged")
        model = model.merge_and_unload()
        model.save_pretrained(merged, safe_serialization=True)
        tok.save_pretrained(merged)
        print("merged ->", merged, flush=True)


if __name__ == "__main__":
    sys.exit(main())
