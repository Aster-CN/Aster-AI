# -*- coding: utf-8 -*-
"""为二次蒸馏准备纯净语料：替换 system 段为当前灵魂 persona，去重，保持其余原样。

用法：
    python -B tools/build_corpus_next.py --data <training_data.jsonl> --memory <aster_memory.json> --out <out.jsonl>
不修改输入文件。
"""
import argparse
import io
import json
import os
import sys


def load_persona(memory_path):
    with io.open(memory_path, encoding="utf-8") as f:
        mem = json.load(f)
    persona = (mem.get("persona") or "").strip()
    if not persona:
        raise SystemExit("persona 为空，停止")
    return persona


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--memory", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--min-answer", type=int, default=4)
    args = ap.parse_args()

    persona = load_persona(args.memory)
    rows, dropped = [], {"empty": 0, "short": 0, "dup": 0, "old_sys": 0}
    seen = set()

    with io.open(args.data, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ex = json.loads(line)
            except ValueError:
                dropped["empty"] += 1
                continue
            msgs = ex.get("messages") or []
            user = next((m.get("content", "") for m in msgs if m.get("role") == "user"), "")
            ai = next((m.get("content", "") for m in msgs if m.get("role") == "assistant"), "")
            user, ai = (user or "").strip(), (ai or "").strip()
            if not user or not ai:
                dropped["empty"] += 1
                continue
            if len(ai) < args.min_answer:
                dropped["short"] += 1
                continue
            key = (user, ai)
            if key in seen:
                dropped["dup"] += 1
                continue
            seen.add(key)
            old_sys = next((m.get("content", "") for m in msgs if m.get("role") == "system"), "")
            if old_sys.strip() != persona:
                dropped["old_sys"] += 1
            rows.append({"messages": [
                {"role": "system", "content": persona},
                {"role": "user", "content": user},
                {"role": "assistant", "content": ai},
            ]})

    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
    with io.open(args.out, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print("persona 字数:", len(persona))
    print("输入样本:", sum(1 for _ in io.open(args.data, encoding="utf-8")))
    print("输出样本:", len(rows))
    print("system 段被换成当前 persona:", dropped["old_sys"])
    print("丢弃:", {k: v for k, v in dropped.items() if k != "old_sys"})
    print("输出:", args.out)


if __name__ == "__main__":
    sys.exit(main())
