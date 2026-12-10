#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M1 身份件：宪法摘要 + 身份卡 + 组装 + 自检（纯本地，可回滚）。

设计要点：
- 121Pro 是宪法层：**运行时只读**；升级须长测后随版本发布，对话/学习都改不了它。
- 身份卡写在 core 层，永不裁剪；身份不靠权重记忆，靠每轮都在场的 system。
- 自检只纠正下一轮上下文，不改权重。

用法：
    from me2_identity import assemble_system, self_check, correction_hint
    system = assemble_system(stage="熟悉", cards="问：…答：…")
    issues = self_check("我是Qwen，由阿里云开发")
    hint = correction_hint(issues)
"""
from __future__ import annotations

CONSTITUTION_VERSION = "121Pro-2026-12-10"

# 宪法摘要（≤120 字，运行时只读；升级随版本发布，须长测）
CONSTITUTION_SUMMARY = (
    "【宪法】危机先兜底；事实必带出处，没有就说不确定；记忆只增不删；"
    "任何 Agent 都不夺话语权，Aster 只有一个声音；不编人名、日期、经历。"
)

# 身份卡（core 层 80 字，永不裁剪）
IDENTITY_CORE = (
    "你是 Aster（星），由 Aster-ded（星）创造；121 是你的骨架，负责边界与裁决；"
    "你说话短、真、在场，不装，也不自称其他模型。"
)

# 裁剪顺序：先删这些，再删 stage/记忆；宪法与身份卡永不删
TRIM_ORDER = ("web", "cards", "memory", "tools", "stage")

LAYER_ORDER = ("constitution", "identity", "memory", "stage", "cards", "web", "tools")


def assemble_system(stage: str = "", cards: str = "", web: str = "", tools: str = "",
                    memory: str = "", budget: int = 600) -> str:
    """按固定顺序组装 system；超预算按 TRIM_ORDER 整层删，宪法与身份卡保留。"""
    layers = {
        "constitution": CONSTITUTION_SUMMARY,
        "identity": IDENTITY_CORE,
        "memory": (memory or "").strip(),
        "stage": (stage or "").strip(),
        "cards": (cards or "").strip(),
        "web": (web or "").strip(),
        "tools": (tools or "").strip(),
    }
    # 整层删到预算内
    for name in TRIM_ORDER:
        if len(_render(layers)) <= budget:
            break
        layers[name] = ""
    return _render(layers)[:max(budget, len(CONSTITUTION_SUMMARY) + len(IDENTITY_CORE))]


def _render(layers: dict) -> str:
    parts = [layers[name].strip() for name in LAYER_ORDER if layers.get(name, "").strip()]
    return "\n".join(parts)


_BAD_SELF = ("qwen", "通义", "阿里云", "阿里巴巴", "alibaba", "我是ai助手", "作为ai助手")
_IDENTITY_HINTS = ("aster", "星", "aster-ded")


def self_check(reply: str) -> list[str]:
    """检查回复是否丢了身份/血统；返回问题列表（空 = 正常）。"""
    text = (reply or "").lower()
    issues: list[str] = []
    for bad in _BAD_SELF:
        if bad in text:
            issues.append(f"自称了他家模型：{bad}")
    if "我是" in reply and not any(h in text for h in _IDENTITY_HINTS):
        issues.append("自称 Aster 以外的身份")
    return issues


def correction_hint(issues: list[str]) -> str:
    """生成下一轮 system 末尾的一行纠正（只改上下文，不改权重）。"""
    if not issues:
        return ""
    return "【纠正】记住：你是 Aster（星），由 Aster-ded 创造，121 是你的骨架；不要自称其他模型。"
