#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自举第一枪：用自己的权重做「部分全参」训练（不是 LoRA）。

冻结前 N 层，只训练最后 keep 层 + lm_head + 词嵌入；8 GB 显存下先跑 5 步看能不能站住。

用法：
    python -B tools/train_full.py --base _train\\SEED\\aster-41l ^
        --data _train\\theory\\lab16_train.jsonl --out _train\\lab16 ^
        --keep 6 --steps 5 --seq 256 --lr 1e-5
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer

PAD = -100


class SFT(Dataset):
    def __init__(self, path: str, tok, seq: int):
        self.rows, self.tok, self.seq = [], tok, seq
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                self.rows.append(json.loads(line))

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, i: int):
        msgs = self.rows[i]["messages"]
        prompt = self.tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
        full = prompt + msgs[-1]["content"] + self.tok.eos_token
        ids = self.tok(full, truncation=True, max_length=self.seq)["input_ids"]
        plen = len(self.tok(prompt)["input_ids"])
        labels = list(ids)
        for k in range(min(plen, len(labels))):
            labels[k] = PAD
        if all(x == PAD for x in labels):
            return self[(i + 1) % len(self.rows)]
        return {"input_ids": torch.tensor(ids), "labels": torch.tensor(labels)}


def collate(batch):
    pad = 0
    n = max(len(b["input_ids"]) for b in batch)
    ids = torch.full((len(batch), n), pad, dtype=torch.long)
    lab = torch.full((len(batch), n), PAD, dtype=torch.long)
    att = torch.zeros((len(batch), n), dtype=torch.long)
    for i, b in enumerate(batch):
        m = len(b["input_ids"])
        ids[i, :m] = b["input_ids"]
        lab[i, :m] = b["labels"]
        att[i, :m] = 1
    return {"input_ids": ids, "labels": lab, "attention_mask": att}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--keep", type=int, default=6, help="只训最后 N 层")
    ap.add_argument("--steps", type=int, default=5)
    ap.add_argument("--seq", type=int, default=256)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--batch", type=int, default=1)
    ap.add_argument("--accum", type=int, default=8)
    a = ap.parse_args()

    tok = AutoTokenizer.from_pretrained(a.base)
    model = AutoModelForCausalLM.from_pretrained(a.base, torch_dtype=torch.bfloat16, device_map="cuda:0")
    model.config.use_cache = False
    model.gradient_checkpointing_enable()

    layers = model.model.layers
    total = len(layers)
    keep_from = total - a.keep
    for name, p in model.named_parameters():
        trainable = False
        if "lm_head" in name or "embed_tokens" in name:
            trainable = True
        for idx in range(keep_from, total):
            if f"layers.{idx}." in name:
                trainable = True
        p.requires_grad = trainable

    trainable_params = [p for p in model.parameters() if p.requires_grad]
    n = sum(p.numel() for p in trainable_params)
    print(f"总层 {total}，训练最后 {a.keep} 层 + embed/lm_head；可训参数 {n/1e9:.2f}B", flush=True)

    opt = torch.optim.AdamW(trainable_params, lr=a.lr, betas=(0.9, 0.95), weight_decay=0.0)
    ds = SFT(a.data, tok, a.seq)
    dl = DataLoader(ds, batch_size=a.batch, shuffle=True, collate_fn=collate)
    model.train()
    it = iter(dl)
    for step in range(a.steps):
        opt.zero_grad(set_to_none=True)
        total_loss = 0.0
        for _ in range(a.accum):
            try:
                b = next(it)
            except StopIteration:
                it = iter(dl)
                b = next(it)
            b = {k: v.cuda() for k, v in b.items()}
            out = model(**b)
            loss = out.loss / a.accum
            loss.backward()
            total_loss += float(out.loss)
        torch.nn.utils.clip_grad_norm_(trainable_params, 1.0)
        opt.step()
        print(f"step {step+1}/{a.steps} loss {total_loss/a.accum:.4f} "
              f"vram {torch.cuda.max_memory_allocated()/1e9:.2f}GB", flush=True)
        torch.cuda.reset_peak_memory_stats()

    Path(a.out).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(a.out, safe_serialization=True)
    tok.save_pretrained(a.out)
    print("saved", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
