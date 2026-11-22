# -*- coding: utf-8 -*-
"""换血第一轮数据集：旧语料 + 新锚点（锚点同题优先），注入当前 persona。

用法：python build_blood1.py
输出：D:\\office\\_train\\dataset_blood1.jsonl
"""

import io
import json
import os

BASE_DATASET = r"D:\office\_train\dataset_next_v2.jsonl"
ANCHORS = r"D:\office\_train\anchors_blood1.jsonl"
OUT = r"D:\office\_train\dataset_blood1.jsonl"
MEMORY = r"D:\Aster_AI\Aster_AI-code\aster_memory.json"


def persona():
    try:
        with io.open(MEMORY, encoding="utf-8") as f:
            p = json.load(f).get("persona")
        if isinstance(p, str) and len(p) > 100:
            return p
    except Exception:
        pass
    raise SystemExit("读不到 persona")


def read_msgs(path):
    rows = []
    with io.open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line)["messages"])
    return rows


def pairs_from_msgs(rows):
    out = []
    for m in rows:
        user = next((x for x in reversed(m) if x.get("role") == "user"), None)
        if not user:
            continue
        i = m.index(user)
        ai = next((x for x in m[i + 1:] if x.get("role") == "assistant"), None)
        if ai:
            out.append((user["content"].strip(), ai["content"].strip()))
    return out


def main():
    sys_p = persona()
    base = pairs_from_msgs(read_msgs(BASE_DATASET))
    anchors = []
    with io.open(ANCHORS, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                anchors.append((r["q"].strip(), r["a"].strip()))

    table = {}
    for q, a in base:
        if q and a:
            table.setdefault(q, a)
    for q, a in anchors:          # 锚点覆盖同题
        table[q] = a

    rows = [{"messages": [{"role": "system", "content": sys_p},
                          {"role": "user", "content": q},
                          {"role": "assistant", "content": a}]}
            for q, a in table.items()]
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("旧语料", len(base), "锚点", len(anchors), "去重后总样本", len(rows))
    print("输出", OUT)


if __name__ == "__main__":
    main()
