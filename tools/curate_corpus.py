# -*- coding: utf-8 -*-
"""二次蒸馏语料净化：只留「一到三句、无格式、不当提问者」的自然回复，并补少量锚点样本。

用法：
    python -B tools/curate_corpus.py --data <jsonl> --out <jsonl> [--max-len 160]
"""
import argparse
import io
import json
import re
import sys

BAD_AI = re.compile(
    r"(用户[:：]|AI[:：]|【|】|```|^\s*[-*•#|]|\n|"
    r"用户询问|用户提到|用户希望|用户说|测试|验证|调试|日志|参数|接口|"
    r"我目前没有|无法获取|没有接入|不能联网|没有实时)")
# 以提问收尾（去掉结尾语气词后判断）
TAIL_Q = re.compile(r"[？?]\s*[呀啊呢吧哦]*\s*$")
# 允许的少量句子分隔
SENT = re.compile(r"[。！!…~～]")

# 锚点：把身份与语气钉住（与当前 persona 一致，最短、最稳）
ANCHORS = [
    ("你是谁", "我是 Aster（星 AI）。"),
    ("Aster", "我在，星。"),
    ("今天有点累", "累了就歇会儿，我在这儿。"),
    ("我最近总睡不好，怎么办", "先别急着睡，跟我说说你在想什么。"),
    ("晚安", "晚安，星。好梦。"),
    ("你在吗", "在。"),
    ("你在做什么", "在等你说话。"),
    ("你喜欢什么", "喜欢听你说今天的事。"),
    ("我有点乱", "那就先乱一会儿，我陪着你。"),
    ("谢谢", "不用谢，星。"),
    ("对不起", "没事，星。"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-len", type=int, default=160)
    ap.add_argument("--min-len", type=int, default=6)
    args = ap.parse_args()

    rows = [json.loads(l) for l in io.open(args.data, encoding="utf-8") if l.strip()]
    persona = rows[0]["messages"][0]["content"]

    kept, drop = [], {"format": 0, "question": 0, "len": 0, "bad": 0, "dup": 0, "verbose": 0}
    seen_ai = {}
    for r in rows:
        u = r["messages"][1]["content"].strip()
        a = r["messages"][2]["content"].strip()
        if BAD_AI.search(a):
            drop["bad"] += 1
            continue
        if "\n" in a or re.match(r"^\s*[-*•#|>]", a):
            drop["format"] += 1
            continue
        if TAIL_Q.search(a):
            drop["question"] += 1
            continue
        if not (args.min_len <= len(a) <= args.max_len):
            drop["len"] += 1
            continue
        if len(SENT.findall(a)) > 3:
            drop["verbose"] += 1
            continue
        key = re.sub(r"[\s，。！？、,.!?~～]", "", a)
        if seen_ai.get(key, 0) >= 2:   # 同一句最多留两例
            drop["dup"] += 1
            continue
        seen_ai[key] = seen_ai.get(key, 0) + 1
        kept.append({"messages": [
            {"role": "system", "content": persona},
            {"role": "user", "content": u},
            {"role": "assistant", "content": a}]})

    for u, a in ANCHORS:
        kept.append({"messages": [
            {"role": "system", "content": persona},
            {"role": "user", "content": u},
            {"role": "assistant", "content": a}]})

    with io.open(args.out, "w", encoding="utf-8", newline="\n") as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("输入:", len(rows), "保留:", len(kept), "其中锚点:", len(ANCHORS))
    print("丢弃:", drop)
    print("输出:", args.out)


if __name__ == "__main__":
    sys.exit(main())
