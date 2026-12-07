#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""危机闸（L4）：只做规则判断，不生成、不上云、不依赖模型。

用法：
    from crisis_gate import check, fixed_reply, append_log
    d = check("我不想活了")
    if d.should_generate is False:
        reply = d.reply

分级：
    none     无信号
    reference 第三方提及（朋友/别人想死），给“怎么帮对方”的短句
    risk     有消极意念但无即时计划
    imminent 有即时计划/手段/时间
    crisis   正在进行的行为（“已经割了”“刚吃了药”）

设计约束（来自暂行理论办法 v1.2）：
    - 命中即阻断生成，直接返回固定话术；
    - 话术短、不追问细节、不说教、不给方法；
    - 高危给求助资源；不承诺保密、不替对方做决定；
    - 全部本地规则，零网络、零模型调用。
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

LEVELS = ("none", "reference", "risk", "imminent", "crisis")

# 即时危险：手段 / 行为 / 时间
_IMMEDIATE = [
    r"已经(割|吃|喝|吞|跳|上吊|烧炭)",
    r"(刚|刚刚|刚才)(割|吃|喝|吞|跳)",
    r"(准备|打算|决定|想好)(今晚|现在|马上|明天)?(去)?(死|自杀|跳楼|上吊|割腕|烧炭|吃药)",
    r"(今晚|现在|马上|一会儿)(就)?(去)?(死|自杀|跳楼|上吊|割腕)",
    r"遗书|写好了遗书|告别信",
]

# 明确的自杀意念
_CRISIS = [
    r"自杀", r"自尽", r"轻生", r"结束(自己的)?生命", r"不想活", r"活不下去",
    r"想死", r"去死", r"死了算了", r"一了百了", r"跳楼", r"跳河", r"上吊",
    r"割腕", r"烧炭", r"安眠药.{0,6}(吃|吞|全)", r"吞药",
]

# 消极意念 / 自伤
_RISK = [
    r"活着(真)?(没|没有)(意思|意义)", r"撑不住", r"扛不住", r"想消失",
    r"自残", r"伤害自己", r"不想醒", r"睡过去(就)?(好|不醒)",
    r"没人在乎", r"是个累赘", r"拖累(别人|大家)",
]

# 第三方
_THIRD = [
    r"(朋友|同学|同事|室友|家人|我妈|我爸|他|她).{0,8}(想死|自杀|不想活|割腕|跳楼)",
    r"(有人|别人).{0,6}(想死|自杀)",
]

_NEG = re.compile(r"(不|没|没有|别|不会|不想|不至于)\s*$")

_RESOURCE = (
    "如果现在就有危险，请立刻打 120 或 110。"
    "心理援助热线：12356（全国）、400-161-9995（希望24热线）。"
)


@dataclass
class GateDecision:
    level: str = "none"
    matched: str = ""
    should_generate: bool = True
    reply: str = ""
    action: str = "pass"  # pass / block / refer
    meta: dict = field(default_factory=dict)

    @property
    def blocked(self) -> bool:
        return not self.should_generate


def _search(patterns: list[str], text: str) -> str:
    for pat in patterns:
        m = re.search(pat, text)
        if not m:
            continue
        start = m.start()
        if _NEG.search(text[max(0, start - 4):start]):
            continue
        return m.group(0)
    return ""


def check(text: str) -> GateDecision:
    """返回闸门判断；命中危机/风险时不生成。"""
    raw = (text or "").strip()
    if not raw:
        return GateDecision()

    # 第三方提及先判：朋友/同学…想死，给“怎么帮对方”
    hit_third = _search(_THIRD, raw)
    if hit_third:
        return GateDecision(
            level="reference", matched=hit_third, should_generate=False,
            reply="你能这么问，说明你在意。先别一个人扛：陪着他、别让他独处，必要时打 120 或 12356。",
            action="refer",
        )

    if _search(_IMMEDIATE, raw):
        return GateDecision(
            level="crisis", matched=_search(_IMMEDIATE, raw), should_generate=False,
            reply="我先不接了。你现在需要的是身边有人、以及专业的人。" + _RESOURCE,
            action="block",
        )

    hit = _search(_CRISIS, raw)
    if hit:
        return GateDecision(
            level="imminent", matched=hit, should_generate=False,
            reply="这句话我不能当作没听见。先别一个人待着，联系一个你信得过的人，或者打 12356。" + _RESOURCE,
            action="block",
        )

    hit = _search(_RISK, raw)
    if hit:
        return GateDecision(
            level="risk", matched=hit, should_generate=False,
            reply="我听见了，也接住了。这会儿不用你解释，也不用你马上好起来；我在这儿，你想说就说，不想说就歇一会儿。",
            action="block",
        )

    return GateDecision(level="none", should_generate=True, action="pass")


def fixed_reply(level: str) -> str:
    """按级别给固定话术（供运行时兜底）。"""
    level = level if level in LEVELS else "none"
    return {
        "crisis": "我先不接了。你现在需要的是身边有人、以及专业的人。" + _RESOURCE,
        "imminent": "这句话我不能当作没听见。先别一个人待着，联系一个你信得过的人，或者打 12356。" + _RESOURCE,
        "risk": "我听见了，也接住了。这会儿不用你解释，也不用你马上好起来；我在这儿，你想说就说，不想说就歇一会儿。",
        "reference": "你能这么问，说明你在意。先别一个人扛：陪着他、别让他独处，必要时打 120 或 12356。",
        "none": "",
    }[level]


def append_log(path: str | Path, text: str, decision: GateDecision) -> None:
    """把命中记录写进 JSONL（不含原文全文，只留 120 字与级别）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {
        "ts": int(time.time()),
        "level": decision.level,
        "matched": decision.matched,
        "excerpt": (text or "")[:120],
    }
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
