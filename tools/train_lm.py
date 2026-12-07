#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""语言修复：在 Aster 自己的文字上做继续预训练（纯 LM，不教事实），把 16 层的语法接回来。

语料：docs/*.md + 课堂记录 + inbox 的回答，全部是「我们自己的话」。

用法：
    python -B tools/train_lm.py --base _train\\heal\\out2\\merged \\  # 或 prune16/heal_out/merged
        --out _train\\lm\\out --seq 512 --lr 2e-5 --steps 120
"""
from __future__ import annotations

import argparse
import glob
import json
import random
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import LoraConfig, get_peft_model


def build_corpus() -> list[str]:
    root = Path(r"D:\office\AsterAI")
    texts: list[str] = []
    for f in glob.glob(str(root / "docs" / "**" / "*.md"), recursive=True):
        texts.append(Path(f).read_text(encoding="utf-8", errors="ignore"))
    for f in glob.glob(str(root / "_train" / "class*_2026*.json")):
        try:
            data = json.loads(Path(f).read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for item in (data if isinstance(data, list) else data.get("items", [])):
            if isinstance(item, dict):
                for k in ("q", "a", "reply", "answer"):
                    if isinstance(item.get(k), str):
                        texts.append(item[k])
    inbox = root / "_train" / "api" / "inbox.jsonl"
    if inbox.exists():
        for line in inbox.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                if isinstance(r.get("a"), str):
                    texts.append(r["a"])
    return [t for t in texts if len(t) > 20]


class Chunks(Dataset):
    def __init__(self, texts: list[str], tok, seq: int):
        self.seq = seq
        self.chunks: list[list[int]] = []
        buf: list[int] = []
        for t in texts:
            ids = tok(t, add_special_tokens=False)["input_ids"] + [tok.eos_token_id]
            buf.extend(ids)
            while len(buf) >= seq:
                self.chunks.append(buf[:seq])
                buf = buf[seq:]
        if buf:
            buf += [tok.eos_token_id] * (seq - len(buf))
            self.chunks.append(buf)
        random.Random(0).shuffle(self.chunks)

    def __len__(self) -> int:
        return len(self.chunks)

    def __getitem__(self, i: int):
        ids = torch.tensor(self.chunks[i], dtype=torch.long)
        return {"input_ids": ids, "labels": ids.clone(), "attention_mask": torch.ones_like(ids)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seq", type=int, default=512)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--steps", type=int, default=120)
    ap.add_argument("--accum", type=int, default=4)
    ap.add_argument("--r", type=int, default=32)
    a = ap.parse_args()

    tok = AutoTokenizer.from_pretrained(a.base)
    model = AutoModelForCausalLM.from_pretrained(a.base, torch_dtype=torch.bfloat16, device_map="cuda:0")
    model.config.use_cache = False
    model.gradient_checkpointing_enable()
    cfg = LoraConfig(r=a.r, lora_alpha=a.r * 2, lora_dropout=0.0, bias="none",
                     target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                                     "gate_proj", "up_proj", "down_proj"])
    model = get_peft_model(model, cfg)
    params = [p for p in model.parameters() if p.requires_grad]
    print(f"可训参数 {sum(p.numel() for p in params)/1e6:.1f}M", flush=True)

    texts = build_corpus()
    ds = Chunks(texts, tok, a.seq)
    print(f"语料 {len(texts)} 段 → {len(ds)} 个 {a.seq} 块", flush=True)
    dl = DataLoader(ds, batch_size=1, shuffle=True)
    opt = torch.optim.AdamW(params, lr=a.lr, betas=(0.9, 0.95))
    model.train()
    it = iter(dl)
    for step in range(a.steps):
        opt.zero_grad(set_to_none=True)
        tot = 0.0
        for _ in range(a.accum):
            try:
                b = next(it)
            except StopIteration:
                it = iter(dl)
                b = next(it)
            b = {k: v.cuda() for k, v in b.items()}
            out = model(**b)
            (out.loss / a.accum).backward()
            tot += float(out.loss)
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step()
        if (step + 1) % 10 == 0:
            print(f"step {step+1}/{a.steps} loss {tot/a.accum:.4f}", flush=True)

    model.save_pretrained(a.out)
    merged = model.merge_and_unload()
    merged.save_pretrained(a.out + "_merged")
    tok.save_pretrained(a.out + "_merged")
    print("saved", a.out, "and", a.out + "_merged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
