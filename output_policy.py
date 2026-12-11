# -*- coding: utf-8 -*-
"""121Pro 输出策略层：陪伴模式下收住字数、限制连续追问。

权重学不会“什么时候别问”时，用规则兜底；规则只做减法，不改写内容。
默认不删问句，只限制“一轮里最多一个问句”，超过的丢掉。
"""
from __future__ import annotations

import re

_SENT_SPLIT = re.compile(r"(?<=[。！？!?…])\s*")


def sentences(text: str) -> list[str]:
    """按句末标点切句，保留标点；空段丢弃。"""
    out: list[str] = []
    for part in _SENT_SPLIT.split((text or "").strip()):
        part = part.strip()
        if part:
            out.append(part)
    return out


def is_question(sent: str) -> bool:
    s = (sent or "").strip()
    if not s:
        return False
    if s.endswith(("？", "?")):
        return True
    if s.endswith(("吗", "呢")):
        return True
    # 只把句末的语气助词当追问；句中「是不是」不算
    return bool(re.search(r"(吗|呢|么)[。！…]?$", s))


def finalize(reply: str, max_sentences: int = 3, max_questions: int = 1,
             drop_questions: bool = False) -> str:
    """陪伴模式输出收口。

    - 最多 max_sentences 句（默认 3）；
    - 每轮最多保留 max_questions 个问句（默认 1），多出来的问句丢掉；
      drop_questions=True 时删掉所有问句（老行为，保留给特殊场景）；
    - 删完为空则保留第一句，绝不回空。
    """
    sents = sentences(reply)
    if not sents:
        return ""

    if drop_questions:
        kept = [s for s in sents if not is_question(s)]
        if kept:
            sents = kept
    else:
        kept, asked = [], 0
        for s in sents:
            if is_question(s):
                if asked >= max(0, int(max_questions)):
                    continue
                asked += 1
            kept.append(s)
        if kept:
            sents = kept

    return "".join(sents[:max(1, int(max_sentences))])
