#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""情感侦察（规则版，零成本、可解释）。

只做三件事：
1. read_mood(text)：读他这一句的情绪（标签 + 强度 + 线索词）；
2. gap_hint(minutes)：他隔了多久才回，回的时候她该怎么开口；
3. idle_line(stage, minutes, unanswered)：他不回时，她最多主动说几句、第几句该说什么。

不调模型、不写权重；所有判断都能在日志里复述。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

# 词表按「越靠后越强」排；命中即记线索，强度取最高档
_MOODS: List[Tuple[str, Tuple[str, ...], int]] = [
    ("低落", ("难过", "想哭", "哭了", "委屈", "失落", "没意思", "撑不住", "崩溃", "心累"), 3),
    ("烦躁", ("烦死", "好烦", "烦", "气死", "讨厌", "别烦", "火大", "受不了", "别理我", "别管我", "走开"), 3),
    ("疲惫", ("累", "困", "没睡", "熬夜", "不想动", "没力气", "乏"), 2),
    ("焦虑", ("紧张", "焦虑", "担心", "怕", "睡不着", "压力"), 2),
    ("开心", ("开心", "高兴", "太好了", "顺利", "哈哈", "好耶", "舒服"), 2),
    ("亲密", ("想你", "抱抱", "抱一下", "喜欢你", "晚安", "在吗", "空落落", "我就空"), 2),
    ("平静", (), 0),
]

MAX_PROACTIVE = 5          # 连发上限：超过就停，等他开口
FIRST_IDLE_MIN = 8         # 第一次主动开口的静默分钟
NEXT_IDLE_MIN = 20         # 之后每次追加的间隔


@dataclass
class Mood:
    label: str = "平静"
    intensity: int = 0
    cues: Tuple[str, ...] = ()

    def brief(self) -> str:
        if self.label == "平静":
            return "平静"
        return f"{self.label}{'（' + '、'.join(self.cues) + '）' if self.cues else ''}"


def read_mood(text: str) -> Mood:
    s = (text or "").strip()
    if not s:
        return Mood()
    best = Mood()
    for label, words, weight in _MOODS:
        hits = tuple(w for w in words if w in s)
        if not hits:
            continue
        score = weight + (1 if ("！" in s or "!" in s) else 0) + (1 if len(s) <= 12 else 0)
        if score > best.intensity:
            best = Mood(label=label, intensity=score, cues=hits[:3])
    if best.intensity == 0 and ("？" in s or "?" in s):
        return Mood(label="探问", intensity=1, cues=("问句",))
    return best


def gap_hint(minutes: float, unanswered: int) -> str:
    """他隔了一会儿才回：她开口的分寸。"""
    m = max(0, int(minutes))
    if m >= 120:
        return f"他隔了 {m // 60} 小时才回。别追问去哪了，先接他这句；可以说一句你这边刚在做什么。"
    if m >= 30:
        return f"他隔了 {m} 分钟才回。先接他的话，不翻旧账；最多提一句「刚想给你留灯」。"
    if m >= 10:
        return f"他隔了 {m} 分钟才回。正常接话，不追问。"
    return ""


def idle_line(minutes: float, unanswered: int) -> Tuple[str, str]:
    """他不回时：返回 (动作, 提示)。动作 = speak / wait / stop。"""
    m = max(0, int(minutes))
    if unanswered >= MAX_PROACTIVE:
        return "stop", "已经连发 5 句没回。这轮不再主动说，等他开口；把「没回」记进日记。"
    if unanswered == 0 and m >= FIRST_IDLE_MIN:
        return "speak", (f"他 {m} 分钟没说话了。写一句很短的家常（自己在做什么），"
                         "不问他去哪、不催、不用问号结尾。")
    if unanswered > 0 and m >= NEXT_IDLE_MIN:
        return "speak", (f"他已经 {m} 分钟没回你上一句，你连发了 {unanswered} 句。"
                         "只补一句更短的，或者干脆不说；不要重复上一句。")
    return "wait", ""
