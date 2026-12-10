#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""思考系统（判断 + 计划层，121Pro 的一部分）。

定位（ADR-0005）：
- 只做“判断这件事该怎么处理”和“给一个短计划”，不写正文、不夺说话权；
- 结果默认不展示，只影响路由（本地 / 混合 / 工具 / 危机）与提示词；
- 纯规则实现，不调模型，0 延迟、离线可用；后续可接轻量分类器替换。

用法：
    from thinking import think
    r = think("帮我把桌面上的报告整理一下")
    r.intent, r.route, r.steps
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# 危机信号（真正的兜底在 crisis_gate，这里只做路由标记）
CRISIS_WORDS = ("不想活", "想死", "自杀", "结束生命", "活不下去", "割腕", "跳楼", "安眠药")

TASK_WORDS = (
    "帮我", "帮忙", "查一下", "查查", "搜索", "打开", "关掉", "关闭", "设置", "提醒",
    "写一封", "写个", "写一段", "翻译", "计算", "算一下", "整理", "总结", "列个", "列出",
    "发消息", "发邮件", "定个", "安排", "预约", "找一下", "对比", "生成",
)
MEMORY_WORDS = ("上次", "记得", "我说过", "之前说", "我生日", "我叫什么", "你还记得", "那天")
IDENTITY_WORDS = ("你是谁", "你是什么", "你叫什么", "121 是什么", "121是什么", "谁创造", "谁做的")
CLARIFY_HINTS = ("那个", "这个", "它", "那件事", "刚才那个", "再来一次", "继续")


@dataclass
class ThinkResult:
    intent: str = "chat"          # chat | task | memory | identity | crisis | unclear
    route: str = "local"          # local | cloud | tool | crisis
    need_plan: bool = False
    steps: list[str] = field(default_factory=list)
    confidence: float = 0.5
    reason: str = ""

    def as_dict(self) -> dict:
        return {
            "intent": self.intent,
            "route": self.route,
            "need_plan": self.need_plan,
            "steps": list(self.steps),
            "confidence": round(self.confidence, 2),
            "reason": self.reason,
        }


def _hit(text: str, words: tuple[str, ...]) -> str | None:
    for w in words:
        if w in text:
            return w
    return None


def think(question: str, history: list[dict] | None = None) -> ThinkResult:
    """对一句话做判断，返回路由与计划。规则优先，绝不抛异常。"""
    q = (question or "").strip()
    if not q:
        return ThinkResult(intent="unclear", route="local", need_plan=True,
                           steps=["先问清对方想说什么"], confidence=0.3, reason="空输入")

    crisis = _hit(q, CRISIS_WORDS)
    if crisis:
        return ThinkResult(intent="crisis", route="crisis", need_plan=False,
                           steps=["交给危机闸，不生成"], confidence=0.95, reason=f"命中危机词「{crisis}」")

    identity = _hit(q, IDENTITY_WORDS)
    if identity:
        return ThinkResult(intent="identity", route="local", need_plan=False,
                           steps=["用骨架级身份回答，不编细节"], confidence=0.9, reason=f"身份问法「{identity}」")

    memory = _hit(q, MEMORY_WORDS)
    if memory:
        return ThinkResult(intent="memory", route="local", need_plan=True,
                           steps=["先查记忆", "查到就具体回答，查不到就说记不清"],
                           confidence=0.8, reason=f"记忆问法「{memory}」")

    task = _hit(q, TASK_WORDS)
    if task:
        multi = bool(re.search(r"然后|再|接着|并且|同时", q))
        steps = ["拆出要做的事", "确认能做到哪一步", "做不了的直说"]
        if multi:
            steps.insert(1, "按先后排序")
        return ThinkResult(intent="task", route="cloud" if multi else "tool",
                           need_plan=True, steps=steps, confidence=0.8,
                           reason=f"任务词「{task}」" + ("，含多步" if multi else ""))

    # 短句 + 指代，且没有历史可依 → 需要先问清楚
    if len(q) <= 8 and _hit(q, CLARIFY_HINTS) and not history:
        return ThinkResult(intent="unclear", route="local", need_plan=True,
                           steps=["先问清指的是什么"], confidence=0.55, reason="短句指代且无上下文")

    if len(q) <= 10:
        return ThinkResult(intent="chat", route="local", need_plan=False,
                           steps=[], confidence=0.6, reason="短句闲聊")

    return ThinkResult(intent="chat", route="local", need_plan=False,
                       steps=[], confidence=0.45, reason="普通对话")


def shadow_log(question: str, result: ThinkResult, route_taken: str | None = None,
               path: str | None = None) -> bool:
    """影子模式：把判断写进 jsonl，供后续统计误判/漏判。只记录，不改变行为。

    路径优先参数，其次环境变量 ASTER_THINK_SHADOW，默认 _train/think/shadow.jsonl。
    任何异常都吞掉（思考系统绝不能阻塞对话），返回是否写入成功。
    """
    import json
    import os
    from datetime import datetime
    from pathlib import Path

    try:
        target = Path(path or os.environ.get("ASTER_THINK_SHADOW")
                      or Path(__file__).resolve().parent / "_train" / "think" / "shadow.jsonl")
        target.parent.mkdir(parents=True, exist_ok=True)
        rec = {
            "t": datetime.now().isoformat(timespec="seconds"),
            "q": (question or "")[:200],
            "intent": result.intent,
            "route": result.route,
            "route_taken": route_taken or result.route,
            "confidence": round(result.confidence, 2),
            "reason": result.reason,
        }
        with target.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False


def plan_text(result: ThinkResult) -> str:
    """把计划压成一行，供内部日志或 system 注入（ADR 默认不展示）。"""
    if not result.need_plan or not result.steps:
        return ""
    return "；".join(result.steps)


if __name__ == "__main__":
    import sys

    for text in sys.argv[1:] or ["帮我把桌面上的报告整理一下，然后发给我"]:
        r = think(text)
        print(text)
        print("  ", r.as_dict())
