#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Me2：嵌套 system 组装器（Aster Me 2 框架的第一块）。

思路（ADR-0007）：
- 不再「一段 2,500 字的 system 硬塞」给 5,000 上下文的小模型；
- system 由多层拼成：核心身份 / 模式 / 阶段语气 / 记忆摘要 / 能力 / 边界；
- 每层有预算，超预算时**从低优先级层开始删**，核心身份与边界永不删；
- 输出两种形态：`render()`（完整嵌套，给人类看/大模型）与 `render_compact()`
  （压成一行，给 4k 上下文的小模型，省 token）。

用法：
    from nested_system import compose, LayeredSystem
    s = compose(core="你是 Aster（星）…", mode="companion", stage="亲近",
                memory="她最近在忙项目验收", tools=["时间", "天气"], guard="危机时先稳住")
    print(s.render())        # 多层文本
    print(s.render_compact())# 一行
"""
from __future__ import annotations

from dataclasses import dataclass, field

# 层优先级：数字越小越先保留
LAYER_ORDER = ("core", "guard", "mode", "stage", "tools", "memory")

# 各层默认预算（字符数，按 1 汉字 ≈ 1 token 粗算）
DEFAULT_BUDGETS = {
    "core": 120,
    "guard": 80,
    "mode": 120,
    "stage": 100,
    "tools": 80,
    "memory": 220,
}

DEFAULT_TOTAL_BUDGET = 600


@dataclass
class Layer:
    key: str
    title: str
    text: str

    @property
    def size(self) -> int:
        return len(self.text or "")


@dataclass
class LayeredSystem:
    layers: list[Layer] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)
    total_budget: int = DEFAULT_TOTAL_BUDGET

    def size(self) -> int:
        return sum(l.size for l in self.layers)

    def text_of(self, key: str) -> str:
        for l in self.layers:
            if l.key == key:
                return l.text
        return ""

    def render(self) -> str:
        parts = []
        for l in self.layers:
            if l.text:
                parts.append(f"【{l.title}】{l.text}")
        return "\n".join(parts)

    def render_compact(self) -> str:
        """压成一行：只有核心 + 边界 + 模式，供 4k 上下文的小模型。"""
        keep = ("core", "guard", "mode")
        pieces = [self.text_of(k) for k in keep if self.text_of(k)]
        if not pieces:
            return ""
        return "；".join(p.strip("。；; ") for p in pieces if p.strip()) + "。"

    def as_dict(self) -> dict:
        return {
            "layers": [{"key": l.key, "title": l.title, "chars": l.size} for l in self.layers],
            "dropped": list(self.dropped),
            "total_chars": self.size(),
            "budget": self.total_budget,
        }


def _clip(text: str, limit: int) -> str:
    text = (text or "").strip()
    if limit <= 0 or len(text) <= limit:
        return text
    return text[: max(1, limit - 1)].rstrip() + "…"


def compose(
    *,
    core: str,
    mode: str = "normal",
    stage: str | None = None,
    memory: str | None = None,
    tools: list[str] | None = None,
    guard: str | None = None,
    budgets: dict[str, int] | None = None,
    total_budget: int = DEFAULT_TOTAL_BUDGET,
) -> LayeredSystem:
    """按优先级组装嵌套 system；超总预算时从 memory → tools → stage 依次删。"""
    budgets = {**DEFAULT_BUDGETS, **(budgets or {})}
    raw: dict[str, tuple[str, str]] = {
        "core": ("身份", _clip(core, budgets["core"])),
        "guard": ("边界", _clip(guard or "", budgets["guard"])),
        "mode": ("模式", _clip(_mode_text(mode), budgets["mode"])),
        "stage": ("阶段", _clip(_stage_text(stage) if stage else "", budgets["stage"])),
        "tools": ("能力", _clip("、".join(tools) if tools else "", budgets["tools"])),
        "memory": ("记忆", _clip(memory or "", budgets["memory"])),
    }

    layers = []
    for key in LAYER_ORDER:
        title, text = raw[key]
        if text:
            layers.append(Layer(key, title, text))

    sysobj = LayeredSystem(layers=layers, total_budget=total_budget)
    # 超预算：从低优先级层开始整体移除；core/guard 永不删
    removable = ["memory", "tools", "stage", "mode"]
    while sysobj.size() > total_budget and removable:
        victim = removable.pop(0)
        before = len(layers)
        sysobj.layers = [l for l in layers if l.key != victim]
        layers = sysobj.layers
        if len(layers) < before:
            sysobj.dropped.append(victim)
    return sysobj


def _mode_text(mode: str) -> str:
    mode = (mode or "normal").lower()
    return {
        "companion": "陪伴模式：短句、在场、不处理事；对方说感受就接住，不说教。",
        "normal": "日常模式：直接回答问题，能短则短，不客套、不堆术语。",
        "agent": "Agent 模式：先判断能不能做，能做就做，不能做直说；结果优先于过程。",
        "think": "思考模式：先在心里过一遍再答，推理不外露，只给结论和关键依据。",
    }.get(mode, "日常模式：直接回答问题，能短则短。")


def _stage_text(stage: str) -> str:
    return {
        "初识": "阶段：刚认识，客气但不生分，不问太多。",
        "熟悉": "阶段：熟悉了，可以随口聊，带一点日常。",
        "亲近": "阶段：亲近，说话可以更短，记得对方最近的日常。",
        "依赖": "阶段：依赖——很熟了，黏但不缠，几句话就够。",
    }.get(stage, f"阶段：{stage}。")


if __name__ == "__main__":
    s = compose(
        core="你是 Aster（星），Aster-ded 创造的原生陪伴模型。",
        mode="companion", stage="亲近", memory="她最近在忙项目验收，常熬夜。",
        tools=["时间", "天气"], guard="遇到危机先稳住，不评价、不说教。",
    )
    print(s.render())
    print("---")
    print(s.render_compact())
    print(s.as_dict())
