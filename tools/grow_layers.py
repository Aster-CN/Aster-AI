"""把 3B 加深到 ~3.5B：按 SOLAR 式「复制中间层」做深度扩展。

用法：
    python grow_layers.py --src <merged-hf-dir> --out <new-hf-dir> --add 5
"""

import argparse
import io
import json
import os
import shutil

import torch
from safetensors.torch import load_file, save_file


def build_order(n_layers, add):
    """在均匀间隔处复制层，返回『新顺序 → 源层号』列表。"""
    if add <= 0:
        return list(range(n_layers))
    step = n_layers / float(add + 1)
    dup_at = sorted({max(1, min(n_layers - 2, int(round(step * (i + 1))) - 1)) for i in range(add)})
    if len(dup_at) < add:  # 兜底：补足数量
        for i in range(n_layers - 2, 0, -1):
            if i not in dup_at:
                dup_at.append(i)
            if len(dup_at) >= add:
                break
        dup_at = sorted(set(dup_at))[:add]
    order = []
    for i in range(n_layers):
        order.append(i)
        if i in dup_at:
            order.append(i)
    return order, sorted(dup_at)


def remap_all(key, positions):
    """把一个旧张量的名字展开成它在新模型里的所有位置（重复层会有多个）。"""
    parts = key.split(".")
    if len(parts) > 2 and parts[0] == "model" and parts[1] == "layers":
        try:
            old = int(parts[2])
        except ValueError:
            return [key]
        news = positions.get(old)
        if not news:
            return [key]
        return [".".join(parts[:2] + [str(n)] + parts[3:]) for n in news]
    return [key]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--add", type=int, default=5)
    ap.add_argument("--init-scale", type=float, default=1.0,
                    help="新增层的 o_proj/down_proj 缩放；1.0=原样复制，0.1=接近恒等")
    args = ap.parse_args()

    cfg = json.load(io.open(os.path.join(args.src, "config.json"), encoding="utf-8"))
    n = int(cfg["num_hidden_layers"])
    order, dup_at = build_order(n, args.add)
    print("原层数 %d → 新层数 %d，复制源层 %s" % (n, len(order), dup_at))
    cfg["num_hidden_layers"] = len(order)
    # transformers 5.x 要求 layer_types 与层数对齐：按复制顺序同步扩展
    if isinstance(cfg.get("layer_types"), list) and len(cfg["layer_types"]) == n:
        lt = cfg["layer_types"]
        cfg["layer_types"] = [lt[i] for i in order]

    os.makedirs(args.out, exist_ok=True)
    # 复制非权重文件
    for name in os.listdir(args.src):
        if name.endswith((".json", ".txt", ".md")) and name != "model.safetensors.index.json":
            shutil.copy2(os.path.join(args.src, name), os.path.join(args.out, name))
    json.dump(cfg, io.open(os.path.join(args.out, "config.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    shards = sorted(f for f in os.listdir(args.src) if f.endswith(".safetensors"))
    print("权重分片:", shards)
    positions = {}
    for j, src_layer in enumerate(order):
        positions.setdefault(src_layer, []).append(j)
    for shard in shards:
        sd = load_file(os.path.join(args.src, shard), device="cpu")
        out = {}
        for k, v in sd.items():
            names = remap_all(k, positions)
            for i, nk in enumerate(names):
                if i == 0 or nk == k:
                    out[nk] = v
                    continue
                if args.init_scale != 1.0 and k.endswith(("self_attn.o_proj.weight",
                                                          "mlp.down_proj.weight")):
                    out[nk] = (v.float() * args.init_scale).to(v.dtype)
                else:
                    out[nk] = v.clone()
        save_file(out, os.path.join(args.out, shard))
        print("  写出", shard, len(out), "张量")
        del sd, out

    # 重写 index（若存在）
    idx_path = os.path.join(args.src, "model.safetensors.index.json")
    if os.path.exists(idx_path):
        idx = json.load(io.open(idx_path, encoding="utf-8"))
        new_map = {}
        for k, shard in idx.get("weight_map", {}).items():
            for nk in remap_all(k, positions):
                new_map[nk] = shard
        idx["weight_map"] = new_map
        idx["metadata"] = idx.get("metadata", {})
        idx["metadata"]["total_size"] = idx["metadata"].get("total_size", 0)
        json.dump(idx, io.open(os.path.join(args.out, "model.safetensors.index.json"), "w",
                               encoding="utf-8"), ensure_ascii=False, indent=2)
    print("完成 →", args.out)


if __name__ == "__main__":
    main()
