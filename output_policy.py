# -*- coding: utf-8 -*-
"""121Pro 输出策略层：陪伴模式下收住字数、去掉句末追问。

权重学不会“不反问”时，用规则兜底；规则只做减法，不改写内容。
"""
from __future__ import annotations

import re

_SENT_SPLIT = re.compile(r"(?<=[。！？!?…])\s*")
_END_PUNCT = "。！？!?…"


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
    # 只把句末的语气助词串当追问；句中「是不是」不算
    return bool(re.search(r"(吗|呢|么)[。！…]?$", s))


def finalize(reply: str, max_sentences: int = 2, drop_questions: bool = True) -> str:
    """陪伴模式输出收口：最多 max_sentences 句，默认删掉句末追问句。

    - 若删完为空，保留第一句（宁可留一句，也不回空）。
    - 不做同义改写，不做内容审查。
    """
    sents = sentences(reply)
    if not sents:
        return ""
    if drop_questions:
        kept = [s for s in sents if not is_question(s)]
        if kept:
            sents = kept
    return "".join(sents[:max(1, int(max_sentences))])
