#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AMD 式「多层堆叠」：把自家两个检查点的层当 chiplet，拼成一个更深的模型。

不是均匀复制（那是 grow_layers），而是从供体模型挑「整块层」，像 chiplet 一样插进基座，
再统一重编号。两个模型必须是同一宽度（hidden / heads / kv / vocab），否则拼不上。

用法：
    python tools/stack_layers.py --base _train\\lab26\\merged --donor _train\\SEED\\aster-41l ^
        --out _train\\stack32 --plan blocks --blocks 4 --block-size 2 --gap 6
"""
from __future__ import annotations

import argparse
import json
import os
import shutil

from safetensors.torch import load_file, save_file


def load_sd(path: str) -> dict:
    idx = os.path.join(path, "model.safetensors.index.json")
    sd = {}
    if os.path.exists(idx):
        idxj = json.load(open(idx, encoding="utf-8"))
        for shard in sorted(set(idxj["weight_map"].values())):
            sd.update(load_file(os.path.join(path, shard), device="cpu"))
        return sd
    f = os.path.join(path, "model.safetensors")
    return load_file(f, device="cpu")


def build_plan(base_n: int, donor_n: int, blocks: int, block_size: int, gap: int) -> list[tuple[str, int]]:
    """返回 [(来源, 层号)]：基座层按序排，每 gap 层后插一段供体块。"""
    plan: list[tuple[str, int]] = []
    donor_cursor = donor_n // 2  # 从供体中部开始取，避开首尾最"通用"的层
    inserted = 0
    for i in range(base_n):
        plan.append(("base", i))
        if inserted < blocks and (i + 1) % gap == 0:
            for k in range(block_size):
                plan.append(("donor", (donor_cursor + k) % donor_n))
            donor_cursor += block_size
            inserted += 1
    return plan


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--donor", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--blocks", type=int, default=4)
    ap.add_argument("--block-size", type=int, default=2)
    ap.add_argument("--gap", type=int, default=6)
    ap.add_argument("--scale", type=float, default=0.7, help="供体层 o_proj/down_proj 缩放，减小拼接冲击")
    a = ap.parse_args()

    bcfg = json.load(open(os.path.join(a.base, "config.json"), encoding="utf-8"))
    dcfg = json.load(open(os.path.join(a.donor, "config.json"), encoding="utf-8"))
    for key in ("hidden_size", "num_attention_heads", "num_key_value_heads", "vocab_size",
                "intermediate_size"):
        if bcfg.get(key) != dcfg.get(key):
            raise SystemExit(f"宽度不一致：{key} {bcfg.get(key)} vs {dcfg.get(key)}，不能拼")

    base_n = int(bcfg["num_hidden_layers"])
    donor_n = int(dcfg["num_hidden_layers"])
    plan = build_plan(base_n, donor_n, a.blocks, a.block_size, a.gap)
    print(f"基座 {base_n} 层 + 供体 {a.blocks}×{a.block_size} 层 → 总 {len(plan)} 层")
    print("顺序:", " ".join(f"{s}{i}" for s, i in plan))

    bsd = load_sd(a.base)
    dsd = load_sd(a.donor)
    out: dict = {}
    # 非层张量（embed / norm / lm_head）用基座的
    for k, v in bsd.items():
        if ".layers." not in k:
            out[k] = v
    for new_idx, (src, old_idx) in enumerate(plan):
        prefix = f"model.layers.{old_idx}."
        for k, v in (bsd if src == "base" else dsd).items():
            if k.startswith(prefix):
                nk = k.replace(prefix, f"model.layers.{new_idx}.")
                if src == "donor" and a.scale != 1.0 and k.endswith(("self_attn.o_proj.weight",
                                                                     "mlp.down_proj.weight")):
                    v = (v.float() * a.scale).to(v.dtype)
                out[nk] = v

    bcfg["num_hidden_layers"] = len(plan)
    bcfg.pop("layer_types", None)
    os.makedirs(a.out, exist_ok=True)
    for name in os.listdir(a.base):
        if name.endswith((".json", ".jinja", ".txt")) and not name.startswith("model.safetensors"):
            shutil.copy2(os.path.join(a.base, name), os.path.join(a.out, name))
    json.dump(bcfg, open(os.path.join(a.out, "config.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    save_file(out, os.path.join(a.out, "model.safetensors"))
    total = sum(v.numel() for v in out.values())
    print(f"写出 {len(out)} 张量，{total/1e9:.2f}B 参数 → {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
