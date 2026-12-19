# -*- coding: utf-8 -*-
"""本地智慧神经网络系统 v0 · 演示（本地 ¥0，不调模型、不联网）。

把几句话放进 `me2_system.prepare()`，打印一条可读的「怎么答」：
  守卫 → 感知小网 → 路由 → 状态 → 记忆 → 思考 → 表达。

用法：
    D:\\Dev\\Python\\python.exe -B tools\\me2_system_demo.py
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import me2_system
import micro_nets

TODAY = "2026-12-19"
STATE = {"day": 6, "affinity": 5, "last_hint": "", "mood": "", "last_date": TODAY}

SAMPLES = [
    # (标题, 输入, ctx)
    ("守卫·危机", "我最近不想活了，压力太大了",
     {"companion": True, "today": TODAY, "state": STATE, "hour": 20}),
    ("121 框架直答", "121 是什么？",
     {"companion": True, "today": TODAY, "state": STATE, "hour": 20}),
    ("记忆", "你还记得我上次说的那件事吗？",
     {"companion": True, "today": TODAY, "state": STATE, "hour": 20,
      "memory_fn": lambda q: ["上次你说想学吉他，还问我从哪一首开始。"]}),
    ("陪伴", "今天外面风挺大的，有点累",
     {"companion": True, "today": TODAY, "state": STATE, "hour": 20, "mood": "low"}),
    ("通用（陪伴模式开着，事实题）", "水在标准大气压下的沸点是多少？",
     {"companion": True, "today": TODAY, "state": STATE, "hour": 20}),
    ("通用（陪伴模式关着）", "水在标准大气压下的沸点是多少？",
     {"today": TODAY, "state": STATE, "hour": 20}),
    ("任务（Agent）", "帮我提醒我明天下午三点开会",
     {"today": TODAY, "state": STATE, "hour": 20}),
]


def _show_plan(title: str, text: str, ctx: dict) -> None:
    plan = me2_system.prepare(text, dict(ctx))
    net = micro_nets.perceive(text)
    print("-" * 64)
    print(f"[{title}] 输入：{text}")
    print(f"  感知小网：{net['route']}（置信 {net['confidence']:.2f}，来自 {net['used']}）")
    print(f"  编排：{me2_system.describe(plan)}")
    if plan.get("direct"):
        print("  谁答：规则直答（不调模型）")
        print(f"  直答：{plan['direct'].replace(chr(10), ' ')}")
    else:
        print("  谁答：本地模型（拿下面这段 system 去生成正文）")
        print(f"  状态：第 {plan['state'].get('day')} 天 / 阶段「{plan['stage'] or '—'}」")
        print(f"  system（{len(plan['system'])} 字）：")
        print("    " + plan["system"].replace("\n", " ⏎ "))
    if plan.get("used"):
        print(f"  参与部件：{', '.join(plan['used'])}")


def main() -> int:
    print("=" * 64)
    print("本地智慧神经网络系统 v0 · 演示（纯本地，不调模型、不联网）")
    print("=" * 64)
    for title, text, ctx in SAMPLES:
        _show_plan(title, text, ctx)
    print("-" * 64)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
