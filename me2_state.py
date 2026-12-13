# -*- coding: utf-8 -*-
"""Me2 状态层（V2）：关系状态是跨轮张量，只由人或授权流程修改。

字段：
- day       认识第几天（首次记为 1）
- affinity  亲近度 0–100（由真实互动累加，不由模型自评）
- last_hint 上一轮留下的钩子（一句话，可空）
- mood      最近一次情绪标记（calm/low/bright，可空）
- last_date 最后互动日期（YYYY-MM-DD）

设计约束（对应 121 的 I4）：模型不能自己改记忆与人格；本模块只做读写与规则，
不调用模型、不生成文本。
"""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

STAGES = (("初识", 1), ("熟悉", 11), ("亲近", 61), ("依赖", 201))


def stage_for(day: int) -> str:
    """天数 → 阶段名（1–10 初识，11–60 熟悉，61–200 亲近，201+ 依赖）。"""
    d = max(1, int(day or 1))
    name = STAGES[0][0]
    for label, start in STAGES:
        if d >= start:
            name = label
    return name


def clamp_affinity(value: int) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return 0


def initial(today: str | None = None) -> dict:
    return {"day": 1, "affinity": 0, "last_hint": "", "mood": "",
            "last_date": today or _dt.date.today().isoformat()}


def touch(state: dict, today: str | None = None, hint: str = "",
          delta: int = 1, mood: str = "") -> dict:
    """一次真实互动：跨日则 day+1，亲近度按 delta 累加（上限 100）。"""
    today = today or _dt.date.today().isoformat()
    out = dict(state or initial(today))
    last = out.get("last_date") or ""
    if last != today:
        out["day"] = int(out.get("day") or 1) + 1
        out["last_date"] = today
    out["affinity"] = clamp_affinity(int(out.get("affinity") or 0) + int(delta or 0))
    if hint:
        out["last_hint"] = str(hint)[:60]
    if mood:
        out["mood"] = str(mood)[:12]
    return out


def badge(state: dict) -> str:
    """徽标文案：💗 陪伴中 · 第N天 · 阶段。"""
    st = state or initial()
    day = max(1, int(st.get("day") or 1))
    return f"💗 陪伴中 · 第{day}天 · {stage_for(day)}"


def load(path: str | Path) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return {**initial(), **data}
    except Exception:  # noqa: BLE001
        pass
    return initial()


def save(path: str | Path, state: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
