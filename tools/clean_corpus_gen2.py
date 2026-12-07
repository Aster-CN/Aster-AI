# -*- coding: utf-8 -*-
"""第二代 3.5B：把语料里"违反产品规则"的部分按最小损失清掉。

规则（对应 docs/plans/2026-11-28-gen2-3.5B.md 的 A 方案，温和版）：
  1. 结尾是问句的，只删最后那句问句，保留前面的正文；
  2. 删完正文为空 / 不足 2 字的，进隔离区，不删；
  3. 正文超过 REPLY_MAX(60) 字的，按句子边界截到 60 以内；
     截不出来（一句话就超长）的进隔离区；
  4. 清洗后若与已有条目重复，弃用（进隔离区，标签 duplicate）。

用法：
    python tools/clean_corpus_gen2.py                # dry-run，只报数
    python tools/clean_corpus_gen2.py --apply        # 写 _train/training_data.clean.jsonl
"""
import argparse
import io
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPLY_MAX = 60
SENT_SPLIT = re.compile(r"(?<=[。！？!?；;])")
QUESTION_END = ("？", "?")


def split_sentences(text):
    return [s for s in SENT_SPLIT.split(text or "") if s.strip()]


def clean_reply(reply):
    """返回 (新回复, 处置)。处置 ∈ unchanged / rewritten / truncated / quarantine:*"""
    text = (reply or "").strip()
    if not text:
        return "", "quarantine:empty"

    def strip_tail_questions(sents):
        """删掉结尾连续的问句，至少保留一句。返回 (sents, 是否改动)。"""
        sents = list(sents)
        changed = False
        while len(sents) > 1 and sents[-1].strip().endswith(QUESTION_END):
            sents.pop()
            changed = True
        return sents, changed

    sents = split_sentences(text)
    if not sents:
        return text, "unchanged"
    sents, changed = strip_tail_questions(sents)
    body = "".join(sents).strip()
    if not body:
        return "", "quarantine:empty"
    # 整条就是一个问句（或被删空到只剩问句）→ 无法改写，隔离
    if body.endswith(QUESTION_END):
        return "", "quarantine:pure_question"
    if len(body) < 2:
        return "", "quarantine:too_short"
    # 3) 超长：按句子边界截，再统一去掉可能留下的尾部问句
    truncated = False
    body = body.replace("您", "你")   # 陪伴型人格不用「您」，蒸馏数据里老师常犯
    if len(body) > REPLY_MAX:
        truncated = True
        out, used = [], 0
        for s in split_sentences(body):
            if used + len(s) > REPLY_MAX:
                break
            out.append(s)
            used += len(s)
        out, _ = strip_tail_questions(out)
        body = "".join(out).strip()
        if not body or body.endswith(QUESTION_END) or len(body) < 2:
            return "", "quarantine:too_long"
    return body, ("truncated" if truncated else ("rewritten" if changed else "unchanged"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=r"D:\AsterAI\training_data.jsonl")
    ap.add_argument("--out", default=os.path.join(ROOT, "_train", "training_data.clean.jsonl"))
    ap.add_argument("--quarantine", default=os.path.join(ROOT, "_train", "quarantine"))
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    rows = [json.loads(l) for l in io.open(args.src, encoding="utf-8") if l.strip()]
    stats = {}
    kept, dropped = [], []
    seen = set()
    for r in rows:
        msgs = r["messages"]
        user, reply = msgs[1]["content"], msgs[2]["content"]
        new, how = clean_reply(reply)
        if how.startswith("quarantine"):
            dropped.append({"how": how, "user": user, "reply": reply})
            stats[how] = stats.get(how, 0) + 1
            continue
        if new in seen:
            dropped.append({"how": "duplicate", "user": user, "reply": reply})
            stats["duplicate"] = stats.get("duplicate", 0) + 1
            continue
        seen.add(new)
        msgs[2]["content"] = new
        kept.append(r)
        stats[how] = stats.get(how, 0) + 1

    print("原始:", len(rows), "| 保留:", len(kept), "| 隔离:", len(dropped))
    for k in sorted(stats):
        print(f"  {k:<26} {stats[k]}")
    q_tail = sum(1 for r in kept if r["messages"][2]["content"].strip().endswith(QUESTION_END))
    long_ = sum(1 for r in kept if len(r["messages"][2]["content"]) > REPLY_MAX)
    print("清洗后问句结尾:", q_tail, "| 超长:", long_)
    print("平均长度: %.1f 字" % (sum(len(r["messages"][2]["content"]) for r in kept) / max(len(kept), 1)))

    if args.apply:
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
        with io.open(args.out, "w", encoding="utf-8", newline="\n") as f:
            for r in kept:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.makedirs(args.quarantine, exist_ok=True)
        with io.open(os.path.join(args.quarantine, "dropped.jsonl"), "w",
                     encoding="utf-8", newline="\n") as f:
            for d in dropped:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")
        print("已写:", args.out)
        print("隔离:", os.path.join(args.quarantine, "dropped.jsonl"))
    else:
        print("（dry-run，未写盘；加 --apply 才写）")


if __name__ == "__main__":
    main()
