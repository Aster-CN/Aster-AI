#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""输出长度策略（2026-12-01 用户定）。

一轮回复的字数预算按模式走：

- 陪伴模式：上限 150 字（短、暖、别讲道理）
- 普通对话 / Agent 单轮：上限 15000 字（长任务、长文、资料整理要能展开）
- 若 15000 字超过当前模型单轮输出上限：改为 3500 字

字数按 UTF-8 字符数算（中文一字算一个字符）；需要 token 数时由调用方按
保守比例（约 1.6 字符/token）换算，这里只给「字」的硬上限。
"""
from __future__ import annotations

COMPANION_MAX_CHARS = 150
GENERAL_MAX_CHARS = 15000
FALLBACK_MAX_CHARS = 3500
CHARS_PER_TOKEN = 1.6  # 中文为主的保守估计



def normalize_mode(mode: str | None) -> str:
    m = (mode or "").strip().lower()
    if m in ("companion", "陪伴", "emotional", "情感"):
        return "companion"
    if m in ("agent", "hybrid_agent", "智能体"):
        return "agent"
    return "chat"


def char_budget(mode: str | None = "chat", model_max_chars: int | None = None) -> int:
    """返回这一轮允许的最大字符数。

    model_max_chars：当前模型单轮输出上限（字符）。None 表示不知道上限。
    规则链：陪伴 150；普通/Agent 15000；超模型上限 → 3500；
    模型上限连 3500 都不到 → 取模型上限的一半，并改用「json 记忆 + 精炼日记」省上下文。
    """
    kind = normalize_mode(mode)
    limit = COMPANION_MAX_CHARS if kind == "companion" else GENERAL_MAX_CHARS
    if model_max_chars is not None and limit > model_max_chars:
        if model_max_chars >= FALLBACK_MAX_CHARS:
            limit = FALLBACK_MAX_CHARS
        else:
            limit = max(64, model_max_chars // 2)
    return limit


def memory_strategy(mode: str | None = "chat", model_max_chars: int | None = None) -> str:
    """小模型时的上下文策略：模型上限不到 3500 字就走「json 记忆 + 精炼日记」。"""
    if model_max_chars is not None and model_max_chars < FALLBACK_MAX_CHARS:
        return "json+diary"
    return "standard"


def token_budget(mode: str | None = "chat", model_max_chars: int | None = None) -> int:
    """按保守比例把字符预算换成 token 数（给 llama-server 的 max_tokens 用）。"""
    return max(16, int(char_budget(mode, model_max_chars) / CHARS_PER_TOKEN))


def truncate(text: str, mode: str | None = "chat", model_max_chars: int | None = None) -> str:
    """保险丝：超预算时按句末/换行截断，尽量不切半句。"""
    budget = char_budget(mode, model_max_chars)
    if len(text) <= budget:
        return text
    head = text[:budget]
    for mark in ("。", "！", "？", "\n", "；", "，"):
        pos = head.rfind(mark)
        if pos >= budget * 0.6:
            return head[: pos + 1]
    return head
