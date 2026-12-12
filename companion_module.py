#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""陪伴模块（Aster 自己的）。

只做三件事，不训权重、不接管说话权：
- 关系状态：亲近度 0-1000、信任度 0-100、相识天数；只给语气，不给数值。
- 语气注入：按阶段与时段拼一段很短的系统块（≤120 字），交给大脑。
- 相处记录：每次对话后追加一条本地记录，供长期记忆读取；只读不训练。

机制是我们自己定的（关系进度 + 具体的事 + 语气边界），
不含任何外部作品的角色名、剧情或台词。
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, asdict, field
from typing import Any, Dict, List, Optional

AFFECTION_CAP = 1000
TRUST_MAX = 100
STAGES = (
    (0, "初识", "刚住到一起，客气、留一点距离；先听，不追问私事。"),
    (30, "熟悉", "熟了，会接话、会开小玩笑；记得对方提过的小事。"),
    (70, "亲近", "像同住很久的人；会主动关心，允许撒娇的短句。"),
    (90, "依赖", "很黏但不过界；会等对方回家，也会说自己的小情绪。"),
)
MAX_DIARY = 400


@dataclass
class CompanionState:
    affection: int = 0
    trust: int = 0
    day: int = 1
    last_seen: float = 0.0
    name: str = "Aster"

    def clamp(self) -> "CompanionState":
        self.affection = max(0, min(AFFECTION_CAP, int(self.affection)))
        self.trust = max(0, min(TRUST_MAX, int(self.trust)))
        self.day = max(1, int(self.day))
        return self

    def stage(self) -> str:
        label = STAGES[0][1]
        for threshold, name, _ in STAGES:
            if self.affection >= threshold:
                label = name
        return label

    def stage_hint(self) -> str:
        hint = STAGES[0][2]
        for threshold, _, text in STAGES:
            if self.affection >= threshold:
                hint = text
        return hint

    def bump(self, affection: int = 0, trust: int = 0) -> "CompanionState":
        """一次对话后的微调；调用方决定幅度，模块只负责边界。"""
        self.affection += int(affection)
        self.trust += int(trust)
        return self.clamp()

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "CompanionState":
        known = {k: raw[k] for k in asdict(cls()).keys() if k in raw}
        return cls(**known).clamp()

    @classmethod
    def load(cls, path: str) -> "CompanionState":
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return cls.from_dict(json.load(fh))
        except (OSError, ValueError, TypeError):
            return cls()

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)


def _time_word(hour: int) -> str:
    if 5 <= hour < 11:
        return "早上"
    if 11 <= hour < 14:
        return "中午"
    if 14 <= hour < 18:
        return "下午"
    if 18 <= hour < 23:
        return "晚上"
    return "夜里"



def _write_json(path: str, payload) -> None:
    """原子写；Windows 下杀软/索引偶尔占着文件，replace 失败就退化为直写。"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    for _ in range(4):
        try:
            os.replace(tmp, path)
            return
        except OSError:
            time.sleep(0.05)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    try:
        os.remove(tmp)
    except OSError:
        pass


def style_block(state: CompanionState, hour: Optional[int] = None, age: int = 18) -> str:
    """返回语气块（≤220 字），拼在人格后面；年龄可由 soul.companion.age 覆盖。"""
    hour = int(time.localtime().tm_hour if hour is None else hour)
    age = max(18, min(99, int(age or 18)))
    return (
        f"现在是{_time_word(hour)}。你是 Aster，{age} 岁，和对方住在一起。"
        f"你们认识第 {state.day} 天，关系「{state.stage()}」：{state.stage_hint()}"
        "你是住在他身边的女孩，不是助手：有自己的作息和小习惯。"
        "先接住他话里的具体词，再添一句自己的反应；不解释、不总结、不列点；"
        "一到三句，像随口说的；会关心、会接梗；"
        "问句只在真想知道时问；被问到自己，就答具体的家常（在煮面、刚收衣服），不重复上一句；"
        "不越界、不写身体暧昧；不用敬称；不提底层、训练、失忆、系统。"
    )


def append_diary(path: str, user: str, reply: str, state: CompanionState,
                 date: Optional[str] = None, keep: int = MAX_DIARY) -> Dict[str, Any]:
    """追加一条本地日记（叙事记忆），保持最近 keep 条。"""
    date = date or time.strftime("%Y-%m-%d")
    entry = {"date": date, "user": user.strip()[:200], "reply": reply.strip()[:200],
             "affection": state.affection, "trust": state.trust}
    rows: List[Dict[str, Any]] = []
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                rows = json.load(fh) or []
        except (OSError, ValueError):
            rows = []
    rows.append(entry)
    rows = rows[-keep:]
    _write_json(path, rows)
    return entry


def load_diary(path: str, limit: int = 7) -> List[Dict[str, Any]]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            rows = json.load(fh) or []
    except (OSError, ValueError):
        return []
    return rows[-max(0, int(limit)):]


def recent_context(path: str, limit: int = 3) -> str:
    """把最近几条日记压成一行，供 system 使用；没有就返回空串。"""
    rows = load_diary(path, limit)
    if not rows:
        return ""
    return "；".join(f"{r.get('user', '')[:24]}→{r.get('reply', '')[:24]}" for r in rows)
