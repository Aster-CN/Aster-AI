#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M2 内置知识包：从自家文档规则化抽「问/答」卡（只吃 Aster 自家文档，可信层）。

规则：
- 按 Markdown 标题切节；标题 → 问题（去掉编号，必要时补「是什么」）；
- 每节取首段前 1–2 句（≤120 字）→ 答案；
- 过滤：表格行、代码块、过短、无中文、以「见」「如下」开头的空话；
- 去重：同问题只留第一条；每份文档上限 60 张，防刷屏；
- 写入 kb_cards 的 cards 表，status='approved'，source=文档相对路径，confidence=0.7。

用法：
    python -B build_cards.py            # 扫描 docs/ 下全部 md
    python -B build_cards.py --dry-run  # 只统计不落库
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from kb_cards import CardsKB, tokenize  # noqa: E402

DOCS = REPO / "docs"
HEAD = re.compile(r"^(#{2,4})\s+(.+)$")
NUM = re.compile(r"^[\d一二三四五六七八九十]+[、.．)）]\s*")
TABLE = re.compile(r"^\s*\|")
FENCE = re.compile(r"^\s*```")
BAD_PREFIX = ("见", "如下", "例如", "参考", "详见")
BAD_HEADS = ("结论", "怎么用", "如何", "为什么", "判断", "复考", "已知缺陷", "一句话",
             "七点", "第一课", "补投", "启动矩阵", "怎么看", "常见问题", "注意", "小结",
             "成绩单", "冰河时代是什么", "复盘", "按语", "附")
MAX_PER_DOC = 60

# 只从「自家权威文档」抽卡；其余文档靠人工精选（core_cards.jsonl）
ALLOW = (
    "docs/architecture/121Pro-总体框架-2026-12-10.md",
    "docs/architecture/121理论-升华版-2026-12-01.md",
    "docs/architecture/121-BM.md",
    "docs/architecture/Me2-嵌套system-2026-12-10.md",
    "docs/architecture/三线研发升级策略-2026-12-10.md",
    "docs/architecture/资料库策略-v2-零污染-2026-12-10.md",
    "docs/architecture/纯模型Me2-身份血统与能力-2026-12-10.md",
    "docs/architecture/思考系统-2026-12-10.md",
    "docs/architecture/冰河时代-2026-12-09.md",
    "docs/architecture/数据策略-2026-12-06.md",
    "docs/architecture/陪伴模块-2026-12-06.md",
    "docs/mod.md",
    "docs/net.md",
    "docs/models/模型卡.md",
)


def sections(md: str):
    """产出 (heading, first_paragraph_text)。"""
    lines = md.splitlines()
    cur_head, buf, in_fence = None, [], False
    for line in lines:
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = HEAD.match(line.strip())
        if m:
            if cur_head and buf:
                yield cur_head, " ".join(buf)
            cur_head, buf = m.group(2).strip(), []
            continue
        if cur_head is None:
            continue
        s = line.strip()
        if not s or TABLE.match(s) or s.startswith(("- ", "* ", "> ")):
            if buf:
                yield cur_head, " ".join(buf)
                buf, cur_head = [], None
            continue
        buf.append(s)
        if len(" ".join(buf)) >= 120:
            yield cur_head, " ".join(buf)
            buf, cur_head = [], None
    if cur_head and buf:
        yield cur_head, " ".join(buf)


def to_question(head: str) -> str:
    q = NUM.sub("", head).strip()
    q = re.sub(r"[：:].*$", "", q).strip()
    if not q:
        return ""
    if q.endswith(("是什么", "吗", "什么", "怎么", "如何", "为什么", "哪些", "多少")):
        return q
    return q + "是什么"


def clean_answer(text: str) -> str:
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)  # 去链接
    s = re.sub(r"[`*_>#]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.split(r"(?<=[。！？])", s)[0] if len(s) > 120 else s
    return s[:120]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--db", default="")
    args = ap.parse_args()
    kb = CardsKB(args.db or None)
    added = skipped = 0

    # 1) 先装人工精选的核心卡（最高可信）
    core = REPO / "_train" / "kb" / "core_cards.jsonl"
    if core.exists():
        import json
        for line in core.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if not args.dry_run:
                kb.add_card(row["q"], row["a"], source=row.get("source", "core"),
                            confidence=0.95, status="approved")
            added += 1
        print(f"core cards loaded: {added}")

    per_doc: dict[str, int] = {}
    for md_path in sorted(DOCS.rglob("*.md")):
        rel = md_path.relative_to(REPO).as_posix()
        if rel not in ALLOW:
            continue
        try:
            text = md_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        seen_q = set()
        for head, para in sections(text):
            q = to_question(head)
            a = clean_answer(para)
            if (not q or len(a) < 15 or len(a) > 120 or not re.search(r"[\u4e00-\u9fff]", a)
                    or q in seen_q or per_doc.get(rel, 0) >= MAX_PER_DOC
                    or len(q) < 4 or len(q) > 24
                    or any(bad in head for bad in BAD_HEADS)):
                skipped += 1
                continue
            if a.startswith(BAD_PREFIX) or "|" in a:
                skipped += 1
                continue
            # 质量闸：问题与答案要有词面重叠，否则大概率是「结论/怎么用」这类空标题
            qt = tokenize(q)
            if qt and len(qt & tokenize(a)) / len(qt) < 0.2:
                skipped += 1
                continue
            seen_q.add(q)
            if not args.dry_run:
                kb.add_card(q, a, source=rel, confidence=0.7, status="approved")
            per_doc[rel] = per_doc.get(rel, 0) + 1
            added += 1
    print(f"cards added: {added}, skipped: {skipped}, docs: {len(per_doc)}")
    for rel, n in sorted(per_doc.items(), key=lambda x: -x[1])[:10]:
        print(f"  {n:3d}  {rel}")
    print(kb.stats())
    kb.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
