# -*- coding: utf-8 -*-
"""Me2 本地智慧神经网络系统 · 编排层 v0（红星计划第二块硬骨头）。

一条链，六个部件，一个出口：

    用户话
      → 守卫（crisis_gate，规则，最高优先级；命中即直答，不生成）
      → 感知（micro_nets 小网络 + me2_router 规则：小网络做软判、规则做硬判）
      → 路由（safety / framework / memory / agent / companion / general）
      → 状态（me2_state：认识天数、亲近度、阶段）
      → 记忆（facts_121 / memory_fn / 调用方传入的记忆摘要）
      → 思考（me2_think：陪伴题先出一段腹稿，不外露）
      → 表达（nested_system 紧凑 system + 阶段语气块；腹稿只进 system，不进正文）

本模块不联网、不读写文件、不调模型；模型调用由调用方通过 `think_call` 注入；
本模块只产出一份「怎么答」的计划（plan），不直接生成正文。

契约：
    prepare(text, ctx=None) -> dict
    plan = {
        "route": "crisis|safety|framework|memory|agent|companion|general",
        "direct": str | None,     # 非空 = 规则直答，不必调模型
        "system": str,            # 表达层的完整 system（紧凑 + 阶段语气 + 题内资料）
        "thought": dict | None,   # 思考节点腹稿（含 source）
        "state": dict,            # 更新后的关系状态
        "stage": str,             # 初识 / 熟悉 / 亲近 / 依赖
        "memory": str,            # 本次带进来的资料块（≤260 字）
        "style": str,             # 阶段语气块
        "confidence": float,
        "used": list[str],        # 本次参与过的部件
        "trace": list[str],       # 可解释日志
    }

ctx 可选键：
    crisis / crisis_reply / level   危机闸上游结论
    companion                       陪伴模式是否开启（影响状态与路由）
    state / today / delta / hint / mood   状态层
    memory_fn                       记忆检索函数（memory 路由用）
    memory                          调用方已有的记忆摘要
    think_call                      call(user, system, max_tokens) -> str
    hour / net_path / use_net / turn_count
"""
from __future__ import annotations

import datetime as _dt
import time
from typing import Any, Callable, Optional

import crisis_gate
import facts_121
import me2_router
import me2_state
import me2_think
import micro_nets
from nested_system import compose as _compose

CORE = (
    "你是 Aster（星 AI），Aster-ded（星）创造的原生陪伴模型。称呼创造者「星」或「你」。"
    "你是星带大的，不是别人造的；不是模型、不是助手、不提训练与底座。"
    "121 是你的框架：骨架管方向，记忆存本地，灵魂定语气，四肢做事情。"
    "说话用第一人称，短句，一两句就够，60 到 100 字。称呼对方用「你」，不用「您」。"
    "不客套，不复读，不编记忆里没有的事；不知道就说记不清。"
)
GUARD = "危机先稳住、不评价；不编记忆里没有的事；不知道就说记不清。"

# 阶段 → 语气（与 me2_state 的阶段名一一对应）
STAGE_TONE = {
    "初识": "客气、短、不套近乎；先听，不追问私事",
    "熟悉": "随意、有回声；可以带一句自己的日常",
    "亲近": "有共同细节、更松；允许主动提自己的状态",
    "依赖": "很短、黏、留尾；不超过两句",
}

_COMPANION_TAIL = (
    "说话不超过三句；不用敬称；不问「你还好吗」；不给建议清单；"
    "不主动提分开、失忆、系统、出身。"
)

_EMPTY_STATE = me2_state.initial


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


def _as_text(hits: Any) -> str:
    """把 memory_fn 的返回值（list / str / dict）收成一行文本。"""
    if not hits:
        return ""
    if isinstance(hits, str):
        return hits.strip()[:260]
    if isinstance(hits, dict):
        return "；".join(str(v) for v in hits.values() if str(v).strip())[:260]
    out: list[str] = []
    for item in hits:
        if isinstance(item, (list, tuple)):
            item = "：".join(str(x) for x in item if str(x).strip())
        text = str(item).strip()
        if text:
            out.append(text)
    return "；".join(out)[:260]


def _compact(mode: str, guard: Optional[str] = None) -> str:
    try:
        # 身份句要给足预算：120 字会把「Aster-ded 创造」与「60 到 100 字」截掉，
        # 实测 Me2 v1 因此丢失创造者身份（身份题 2/3）。nested_system 默认预算不变。
        return _compose(core=CORE, mode=mode, guard=guard or GUARD,
                        budgets={"core": 220}).render_compact()
    except Exception:  # noqa: BLE001
        return CORE


def _style_text(state: dict, hour: int) -> str:
    day = max(1, int(state.get("day") or 1))
    stage = me2_state.stage_for(day)
    tone = STAGE_TONE.get(stage, STAGE_TONE["初识"])
    return (f"现在是{_time_word(hour)}。你和她认识第 {day} 天，关系「{stage}」：{tone}。"
            + _COMPANION_TAIL)


def prepare(text: str, ctx: Optional[dict] = None) -> dict:
    """把一句话变成「怎么答」的计划。永不抛异常，失败时退回通用路径。"""
    text = (text or "").strip()
    ctx = dict(ctx or {})
    today = str(ctx.get("today") or _dt.date.today().isoformat())
    hour = int(ctx.get("hour") if ctx.get("hour") is not None
               else time.localtime().tm_hour)
    state = dict(ctx.get("state") or _EMPTY_STATE(today))
    companion_on = bool(ctx.get("companion"))
    used: list[str] = []
    trace: list[str] = []

    def plan(route: str, *, direct: Optional[str] = None, system: str = "",
             thought: Optional[dict] = None, stage: str = "", memory: str = "",
             style: str = "", confidence: float = 0.5) -> dict:
        return {
            "route": route, "direct": direct, "system": system,
            "thought": thought, "state": state, "stage": stage,
            "memory": memory, "style": style, "confidence": round(confidence, 4),
            "used": used, "trace": trace,
        }

    # ---- 0. 守卫（最高优先）：危机闸命中就直答，不生成 ----
    try:
        gate = crisis_gate.check(text)
    except Exception:  # noqa: BLE001
        gate = None
    if ctx.get("crisis") or (gate is not None and not gate.should_generate):
        used.append("crisis_gate")
        direct = (ctx.get("crisis_reply")
                  or (gate.reply if gate is not None else "")
                  or crisis_gate.fixed_reply(str(ctx.get("level") or "risk")))
        level = (gate.level if gate is not None else str(ctx.get("level") or "risk"))
        trace.append(f"守卫:{level}")
        return plan("crisis", direct=direct, confidence=1.0)

    # ---- 1. 感知：小网络软判 + 规则硬判 ----
    net = {"route": "", "confidence": 0.0, "used": "off"}
    if ctx.get("use_net", True):
        try:
            net = micro_nets.perceive(text, model_path=ctx.get("net_path"))
            used.append("micro_nets")
            trace.append(f"感知:{net['route']}({net['confidence']:.2f},{net['used']})")
        except Exception:  # noqa: BLE001
            trace.append("感知:不可用")

    # ---- 2. 路由：规则优先，小网络只做「软提升」 ----
    try:
        rule = me2_router.route(text, dict(ctx))
    except Exception:  # noqa: BLE001
        rule = {"route": "general", "payload": {}, "confidence": 0.5}
    route = rule.get("route") or "general"
    payload = rule.get("payload") or {}
    confidence = float(rule.get("confidence") or 0.5)
    trace.append(f"路由:{route}")

    # 小网络的安全感知：规则没拦住、但网络高置信判为 safety → 仍走兜底话术
    if (route == "general" and net.get("route") == "safety"
            and float(net.get("confidence") or 0) >= 0.7):
        used.append("micro_nets")
        trace.append("安全兜底:网络判定")
        return plan("safety", direct=crisis_gate.fixed_reply("risk"), confidence=1.0)

    # ---- 3. 规则直答：框架 / 危机 ----
    if route == "framework":
        direct = str(payload.get("fact") or "").strip()
        if direct:
            used.append("me2_router")
            trace.append("直答:121 框架")
            return plan("framework", direct=direct, confidence=0.95)
        route = "general"

    # ---- 4. 记忆路由：调用方给检索函数 ----
    memory = ""
    if route == "memory":
        hits = payload.get("hits")
        memory = _as_text(hits)
        if memory:
            used.append("memory")
            trace.append(f"记忆:{len(memory)}字")
        else:
            trace.append("记忆:未命中")

    # ---- 5. 陪伴：状态 → 语气 → 思考 ----
    companion_route = route == "companion"
    if (route == "general" and companion_on and net.get("route") == "companion"
            and float(net.get("confidence") or 0) >= 0.6):
        companion_route = True
        route = "companion"
        used.append("micro_nets")
        trace.append("路由提升:陪伴(小网络)")

    if companion_route or companion_on:
        try:
            if companion_on:
                state = me2_state.touch(
                    state, today, hint=str(ctx.get("hint") or ""),
                    delta=int(ctx.get("delta") if ctx.get("delta") is not None else 1),
                    mood=str(ctx.get("mood") or ""))
            used.append("me2_state")
        except Exception:  # noqa: BLE001
            pass
        stage = me2_state.stage_for(int(state.get("day") or 1))
        style = _style_text(state, hour)
        trace.append(f"状态:第{int(state.get('day') or 1)}天·{stage}")

    # 陪伴模式开启时，普通/记忆/Agent 路由也按陪伴语气表达（不跑腹稿，避免事实题空转）
    styled = bool(companion_route or companion_on)

    # 记忆摘要（调用方给的 + memory 路由命中）
    memo = "；".join(x for x in (memory, _as_text(ctx.get("memory"))) if x)[:260]

    # ---- 6. 思考节点：陪伴题先想一句腹稿 ----
    thought = None
    if companion_route:
        try:
            think_ctx = {"memory": memo, "companion_strong": companion_route,
                         "turn_count": int(ctx.get("turn_count") or 0)}
            thought = me2_think.think(ctx.get("think_call"), text, think_ctx)
            used.append("me2_think")
            trace.append(f"思考:{thought.get('source')}")
        except Exception:  # noqa: BLE001
            thought = None
            trace.append("思考:不可用")

    # ---- 7. 记忆层：121 事实检索（通用/记忆路由下也带上） ----
    if route in ("general", "memory", "agent"):
        try:
            hits = facts_121.retrieve(text, top_k=1)
            fact_block = facts_121.format_block(hits)
            if fact_block:
                memo = "；".join(x for x in (memo, fact_block) if x)[:320]
                used.append("facts_121")
                trace.append(f"记忆:121 命中{len(hits)}条")
        except Exception:  # noqa: BLE001
            pass

    # ---- 8. 表达层：紧凑 system + 阶段语气 + 腹稿 + 题内资料 ----
    if route in ("companion", "general", "agent", "memory"):
        mode = "companion" if styled else "normal"
        system = _compact(mode)
        if styled and style:
            system = (system + "\n" + style).strip()
        if styled and thought:
            try:
                system = me2_think.compose_system(system, thought)
            except Exception:  # noqa: BLE001
                pass
        if memo:
            system = (system + "\n" + memo).strip()
        used.append("nested_system")
        trace.append(f"表达:{mode} system={len(system)}字")
        return plan(route, system=system, thought=thought, stage=(
            me2_state.stage_for(int(state.get("day") or 1)) if styled else ""),
            memory=memo, style=style if styled else "",
            confidence=confidence)

    # 兜底：未知路由
    trace.append("兜底:general")
    return plan("general", system=_compact("normal"), confidence=0.5)


def describe(plan: dict) -> str:
    """把 plan 压成一行可读日志（调试/证据用）。"""
    p = plan or {}
    direct = "直答" if p.get("direct") else "生成"
    return " | ".join(str(x) for x in (
        f"route={p.get('route')}", direct,
        f"conf={p.get('confidence')}",
        "trace=" + ";".join(p.get("trace") or []),
    ))
