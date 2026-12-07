#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 41 层种子里「提炼」一个 1.5B 的 Aster（深度裁剪 + 保留首尾层）。

思路：Aster 的身份与口径在首层附近（词嵌入/低层）与最后几层（lm_head 出口）最重，
中间层冗余度高。保留首 6 层 + 尾 6 层 + 中间 4 个「骨架层」，拼成 16 层。

用法：
    python -B tools/prune_layers.py --src _train\\SEED\\aster-41l --out _train\\prune15
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import torch
from safetensors import safe_open
from safetensors.torch import save_file


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--layers", default="", help="显式层号，如 0,1,2,3,14,20,40")
    a = ap.parse_args()

    src, out = Path(a.src), Path(a.out)
    cfg = json.loads((src / "config.json").read_text(encoding="utf-8"))
    total = int(cfg["num_hidden_layers"])

    if a.layers:
        keep = [int(x) for x in a.layers.split(",") if x.strip()]
    else:
        keep = list(range(0, 6)) + [14, 20, 26, 32] + list(range(total - 6, total))
    keep = [i for i in keep if i < total]
    print(f"源 {total} 层 → 保留 {len(keep)} 层: {keep}")

    cfg["num_hidden_layers"] = len(keep)
    cfg.pop("layer_types", None)
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    for name in ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja",
                 "generation_config.json", "vocab.json", "merges.txt", "special_tokens_map.json"):
        if (src / name).exists():
            shutil.copy2(src / name, out / name)

    files = sorted(src.glob("*.safetensors"))
    new_state = {}
    idx_map = {old: new for new, old in enumerate(keep)}
    for f in files:
        with safe_open(str(f), framework="pt", device="cpu") as sf:
            for k in sf.keys():
                t = sf.get_tensor(k)
                if k.startswith("model.layers."):
                    parts = k.split(".")
                    layer = int(parts[2])
                    if layer not in idx_map:
                        continue
                    newk = ".".join(["model", "layers", str(idx_map[layer])] + parts[3:])
                else:
                    newk = k
                new_state[newk] = t.to(torch.bfloat16)
    save_file(new_state, str(out / "model.safetensors"))
    n = sum(v.numel() for v in new_state.values())
    print(f"张量 {len(new_state)}，参数 {n/1e9:.2f}B → {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
