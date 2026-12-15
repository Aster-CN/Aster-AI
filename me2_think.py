# -*- coding: utf-8 -*-
"""Me2 思考节点（V3 起头）：说话前先在本地做一次私有推理。

定位：
- 思考用的是同一个本地小模型，但**只产出一段很短的结构化腹稿**，不直接给用户；
- 腹稿包含：对方现在需要什么、情绪落点、该不该接/该怎么接、准备说的第一层意思；
- 表达节点拿着腹稿说话，规则要求「不许把腹稿原样念出来，不许提思考过程」；
- 简单寒暄、确定性答复（时间/危机/框架直答）不思考，省延迟。

契约：
    should_think(text, ctx) -> bool
    think(call, text, ctx) -> {"need","affect","stance","brief","source"}
    compose_system(base, thought) -> str   # 把腹稿拼进 system（只在表达节点用）

call(prompt, system, max_tokens) -> str 由调用方注入（本地 llama-server 或云端），
本模块不直接联网、不写文件。
"""
from __future__ import annotations

import json
import re

from thinking import think as rule_think

_THINK_SYSTEM = (
    "你是 Aster 的内部思考层，只说腹稿，不给用户看。\n"
    "固定四行，每行不超过 20 字，例子：\n"
    "对方说：今天好累。\n"
    "需要：先让对方歇一歇\n"
    "情绪：累、不想多说\n"
    "分寸：接住，不追问\n"
    "意思：我这边也慢下来\n"
    "照这个格式回答下一句，不要写正文。"
)


def _first_line(raw: str) -> str:
    for line in (raw or "").splitlines():
        line = line.strip()
        if line and not any(w in line for w in _LEAK_WORDS):
            return line[:40]
    return ""

_LEAK_WORDS = ("腹稿", "思考层", "我认为我应该", "作为AI", "思考过程")

# 不值得思考的：寒暄、确认、极短语气词、确定性直答
_SKIP = ("嗯", "哦", "好", "行", "在", "晚安", "早安", "拜拜", "再见", "谢谢", "哈哈")

# 感知层合并（2026-12-15）：用 micro_nets 的小网络+规则判这句像哪条路。
# 思考只服务陪伴；事实题（general）、121 框架题、危机题先由路由/框架/守卫截走，不空想。
_NO_THINK_ROUTES = ("general", "121", "safety")


def _perceive_route(text: str) -> str:
    try:
        import micro_nets
        return str(micro_nets.perceive(text).get("route") or "")
    except Exception:  # noqa: BLE001
        return ""


def should_think(text: str, ctx: dict | None = None) -> bool:
    """想不想：寒暄/确定性直答/极短句跳过；感知层合并后，事实题与框架题也跳过。"""
    ctx = ctx or {}
    if ctx.get("direct_answer") or ctx.get("crisis"):
        return False
    q = (text or "").strip()
    if not q:
        return False
    if len(q) <= 2:
        return False
    if q in _SKIP:
        return False
    route = str(ctx.get("route") or "") or _perceive_route(q)
    if route in _NO_THINK_ROUTES:
        return False
    return True


def _parse(raw: str) -> dict:
    text = (raw or "").strip()
    out = {}
    for line in text.splitlines():
        m = re.match(r"\s*(需要|情绪|分寸|意思)\s*[:：]\s*(.+)", line)
        if m:
            out[m.group(1)] = m.group(2).strip()[:40]
    return out


def _fallback(text: str) -> dict:
    """模型没给出合法腹稿时，用规则层兜一个（thinking.think 不调模型）。"""
    r = rule_think(text)
    need = "先接住对方的话" if r.intent == "chat" else "先弄清对方要什么"
    affect = "平静" if r.intent == "chat" else r.intent
    stance = "接住" if r.intent in ("chat", "memory") else "先确认"
    return {"need": need, "affect": affect, "stance": stance,
            "brief": (text or "").strip()[:20], "source": "rule"}


def think(call, text: str, ctx: dict | None = None) -> dict:
    """一次私有推理。call 失败/输出不合法时退回规则，不抛异常。"""
    ctx = ctx or {}
    if not should_think(text, ctx):
        return {**_fallback(text), "source": "skip"}
    memory = str(ctx.get("memory") or "")[:120]
    user = (f"记忆：{memory}\n" if memory else "") + f'对方说：「{(text or "").strip()[:80]}」'
    try:
        raw = call(user, _THINK_SYSTEM, 96) or ""
    except Exception:  # noqa: BLE001
        return _fallback(text)
    parsed = _parse(raw)
    if not parsed.get("意思") and not parsed.get("需要"):
        line = _first_line(raw)
        if not line:
            return _fallback(text)
        out = _fallback(text)
        out["brief"] = line
        out["source"] = "model_free"
        return out
    base = _fallback(text)
    mapping = (("need", "需要"), ("affect", "情绪"), ("stance", "分寸"), ("brief", "意思"))
    for key, cn in mapping:
        base[key] = parsed.get(cn, base[key])
    # 腹稿里混进正文就丢弃，保证它只是「想」不是「说」
    if any(w in base.get("brief", "") for w in _LEAK_WORDS):
        base["brief"] = ""
    base["source"] = "model"
    return base


def compose_system(base: str, thought: dict | None) -> str:
    """把腹稿拼进 system；表达节点按腹稿说话，但不许念出来。"""
    t = thought or {}
    if not t.get("source") or t.get("source") == "skip":
        return base
    brief = str(t.get("brief") or "").strip()
    if not brief:
        return base
    block = f"（你刚在心里想的是：{brief[:40]}。照这个感觉说一到三句，别复述，别提问。）"
    return (base + "\n" + block).strip()


def to_json(thought: dict) -> str:
    return json.dumps(thought or {}, ensure_ascii=False)
