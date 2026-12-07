#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多通道堆叠：像插多条 chiplet 通道一样，把多个自家检查点的层交替插入基座。

与 stack_layers.py 的区别：可以给多个供体（通道），每个通道按自己的位置与块大小贡献层，
插入时按 gap 轮转通道，形成"多通道"堆叠。

用法：
    python tools/stack_multi.py --base _train\\lab26\\merged --out _train\\stack36 ^
        --channel _train\\SEED\\aster-41l:18:4:2 ^
        --channel _train\\lab26\\merged:10:4:1 ^
        --gap 6 --scale 0.7

    --channel <路径>:<起始层>:<共取几层>:<每块几层>
"""
from __future__ import annotations

import argparse
import json
import os
import shutil

from safetensors.torch import load_file, save_file


def load_sd(path: str) -> dict:
    idx = os.path.join(path, "model.safetensors.index.json")
    if os.path.exists(idx):
        idxj = json.load(open(idx, encoding="utf-8"))
        sd = {}
        for shard in sorted(set(idxj["weight_map"].values())):
            sd.update(load_file(os.path.join(path, shard), device="cpu"))
        return sd
    return load_file(os.path.join(path, "model.safetensors"), device="cpu")


def parse_channel(spec: str) -> dict:
    path, start, take, block = spec.rsplit(":", 3)
    return {"path": path, "start": int(start), "take": int(take), "block": int(block)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--channel", action="append", required=True)
    ap.add_argument("--gap", type=int, default=6)
    ap.add_argument("--scale", type=float, default=0.7)
    a = ap.parse_args()

    chans = [parse_channel(s) for s in a.channel]
    bcfg = json.load(open(os.path.join(a.base, "config.json"), encoding="utf-8"))
    base_n = int(bcfg["num_hidden_layers"])
    for c in chans:
        dcfg = json.load(open(os.path.join(c["path"], "config.json"), encoding="utf-8"))
        for key in ("hidden_size", "num_attention_heads", "num_key_value_heads", "vocab_size", "intermediate_size"):
            if bcfg.get(key) != dcfg.get(key):
                raise SystemExit(f"{c['path']} 宽度不一致：{key} {bcfg.get(key)} vs {dcfg.get(key)}")
        c["n"] = int(dcfg["num_hidden_layers"])

    # 每条通道的取层队列（逐块切分）
    queues = []
    for c in chans:
        layers = [(c["start"] + i) % c["n"] for i in range(c["take"])]
        blocks = [layers[i:i + c["block"]] for i in range(0, len(layers), c["block"])]
        queues.append({"c": c, "blocks": blocks, "i": 0})

    plan: list[tuple[int, int]] = []  # (通道下标, 层号)
    cursor = 0
    round_i = 0
    for i in range(base_n):
        plan.append((-1, i))
        if (i + 1) % a.gap == 0 and any(q["i"] < len(q["blocks"]) for q in queues):
            q = queues[round_i % len(queues)]
            if q["i"] < len(q["blocks"]):
                for lay in q["blocks"][q["i"]]:
                    plan.append((round_i % len(queues), lay))
                q["i"] += 1
                round_i += 1
            else:  # 该通道用完，换下一条
                for k in range(len(queues)):
                    cand = queues[(round_i + k) % len(queues)]
                    if cand["i"] < len(cand["blocks"]):
                        for lay in cand["blocks"][cand["i"]]:
                            plan.append(((round_i + k) % len(queues), lay))
                        cand["i"] += 1
                        round_i += 1
                        break

    print(f"总层数 {len(plan)}（基座 {base_n} + 供体 {len(plan) - base_n}）")
    desc = []
    for ch, lay in plan:
        desc.append(f"b{lay}" if ch < 0 else f"ch{ch}:{lay}")
    print("顺序:", " ".join(desc))

    bsd = load_sd(a.base)
    dsd = [load_sd(c["path"]) for c in chans]
    out: dict = {}
    for k, v in bsd.items():
        if ".layers." not in k:
            out[k] = v
    for new_idx, (ch, old) in enumerate(plan):
        prefix = f"model.layers.{old}."
        src = bsd if ch < 0 else dsd[ch]
        for k, v in src.items():
            if k.startswith(prefix):
                nk = k.replace(prefix, f"model.layers.{new_idx}.")
                if ch >= 0 and a.scale != 1.0 and k.endswith(("self_attn.o_proj.weight", "mlp.down_proj.weight")):
                    v = (v.float() * a.scale).to(v.dtype)
                out[nk] = v

    bcfg["num_hidden_layers"] = len(plan)
    bcfg.pop("layer_types", None)
    os.makedirs(a.out, exist_ok=True)
    for name in os.listdir(a.base):
        if name.endswith((".json", ".jinja", ".txt")) and not name.startswith("model.safetensors"):
            shutil.copy2(os.path.join(a.base, name), os.path.join(a.out, name))
    json.dump(bcfg, open(os.path.join(a.out, "config.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    save_file(out, os.path.join(a.out, "model.safetensors"))
    total = sum(v.numel() for v in out.values())
    print(f"写出 {len(out)} 张量，{total / 1e9:.2f}B 参数 → {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
