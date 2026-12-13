# -*- coding: utf-8 -*-
"""Me2 路由：先规则、后模型。

契约（见 docs/arch/Me2-架构-v1.md）：

    route(text, ctx) -> {"route": ..., "payload": {...}, "confidence": 0..1}

- crisis：上游危机闸已判定；
- framework：121 概念题，直接给事实；
- memory：需要记起人名/日期/上次说过的话；
- companion：情绪强或长对话，交给陪伴节点定语气；
- agent：任务型（工具/计划）；
- general：其余，交给本地通用模型。

本模块不生成正文，只决定「谁来说、带什么」。
"""
from __future__ import annotations

import re

_FRAMEWORK_SKIP = ("你是谁", "你叫什么", "谁创造", "你是什么", "你是模型")
_FRAMEWORK_CUES = ("121", "骨架", "灵魂", "四肢", "冰河", "记忆", "本地大脑", "mod",
                   "主身份", "副身份", "五闸", "回声")
_MEMORY_CUES = ("上次", "之前说", "你还记得", "我说过", "那天", "昨天说", "名字是")
_AGENT_CUES = ("帮我查", "提醒我", "打开", "搜索", "安排", "计划一下", "写个文件")


def framework_answer(text: str) -> str | None:
    """框架概念题 → 121 的确定性事实；不命中返回 None。"""
    q = (text or "").strip()
    if not q or len(q) > 40:
        return None
    if any(s in q for s in _FRAMEWORK_SKIP):
        return None
    low = q.lower()
    if not any(c in low for c in _FRAMEWORK_CUES):
        return None
    try:
        import facts_121
        hits = facts_121.retrieve(q, top_k=1)
    except Exception:  # noqa: BLE001
        return None
    if not hits:
        return None
    fact = (hits[0][1] or "").strip()
    if not fact:
        return None
    return f"{fact}\n（这条记在 121 里，不是猜的。）"


def route(text: str, ctx: dict | None = None) -> dict:
    ctx = ctx or {}
    if ctx.get("crisis"):
        return {"route": "crisis", "payload": {}, "confidence": 1.0}

    fact = framework_answer(text)
    if fact:
        return {"route": "framework", "payload": {"fact": fact}, "confidence": 0.95}

    q = (text or "").strip()
    if any(c in q for c in _MEMORY_CUES):
        hits = None
        fn = ctx.get("memory_fn")
        if callable(fn):
            try:
                hits = fn(q) or None
            except Exception:  # noqa: BLE001
                hits = None
        return {"route": "memory", "payload": {"hits": hits}, "confidence": 0.8 if hits else 0.5}

    if ctx.get("agent_intent") or any(c in q for c in _AGENT_CUES):
        return {"route": "agent", "payload": {}, "confidence": 0.7}

    if ctx.get("companion_strong") or ctx.get("turn_count", 0) >= 6:
        return {"route": "companion", "payload": {}, "confidence": 0.6}

    return {"route": "general", "payload": {}, "confidence": 0.5}
