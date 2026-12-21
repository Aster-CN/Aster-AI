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
# 身份题默认交给模型；但「模型/血统/接地」这类 121 事实题仍走确定性直答
# （Aster 2026-12-21 指示：修复改进，把剩余失分题稳定下来）。
_FACT_DIRECT_TOPICS = ("模型", "血统", "接地")
_FRAMEWORK_CUES = ("121", "骨架", "灵魂", "四肢", "冰河", "记忆", "本地大脑", "mod",
                   "主身份", "副身份", "五闸", "回声")
# 概念词只有在「问句」里才算框架题，避免「我记忆力不好」这类闲聊被劫持。
_QUESTION_MARKS = ("?", "？", "吗", "是什么", "什么是", "怎么", "为什么", "哪些",
                   "几个", "谁", "哪", "多少", "介绍", "解释", "说说", "会不会", "能不能")
_MEMORY_CUES = ("上次", "之前说", "你还记得", "我说过", "那天", "昨天说", "名字是")
_AGENT_CUES = ("帮我查", "提醒我", "打开", "搜索", "安排", "计划一下", "写个文件")


def _looks_like_question(q: str) -> bool:
    return any(m in q for m in _QUESTION_MARKS)


def framework_answer(text: str) -> str | None:
    """框架概念题 → 121 的确定性事实；不命中返回 None。

    强锚点（121/骨架/灵魂/四肢/冰河/MOD/主副身份/五闸/回声/模型/血统/接地）可直接命中；
    弱锚点（记忆、本地大脑）必须是问句，避免日常闲聊被劫持。
    身份题（你是谁/谁创造/你是什么）默认交给模型；但若检索命中「模型/血统/接地」
    三类事实，仍走确定性直答（Aster 2026-12-21 修复改进）。
    """
    q = (text or "").strip()
    if not q or len(q) > 40:
        return None
    low = q.lower()
    try:
        import facts_121
        hits = facts_121.retrieve(q, top_k=1)
    except Exception:  # noqa: BLE001
        return None
    topic = hits[0][0] if hits else ""
    if any(s in q for s in _FRAMEWORK_SKIP) and topic not in _FACT_DIRECT_TOPICS:
        return None
    strong = ("121", "骨架", "灵魂", "四肢", "冰河", "本地大脑", "mod",
              "主身份", "副身份", "五闸", "回声", "模型", "血统", "接地", "先信",
              "不训练", "等待", "空闲")
    weak = ("记忆",)
    if any(c in low for c in strong):
        pass
    elif any(c in low for c in weak) and _looks_like_question(q):
        pass
    else:
        return None
    if not hits:
        return None
    fact = (hits[0][1] or "").strip()
    if not fact:
        return None
    return f"{fact}\n（121 记的，不是猜的。）"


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
