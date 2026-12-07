# -*- coding: utf-8 -*-
"""121Pro 宿主侧内核：Agent 契约、能力路由、Plan 解析与守卫。

这一层是**纯逻辑**（只用标准库、不碰 Tk / 网络 / 磁盘），所以能在单测里跑完；
`agent_gui.py` 负责把它的结论接到真实的模型、MOD 与记忆上。

设计见 docs/architecture/121Pro.md。三条不变量：
  1. 主体没有人格，人格属于 Agent（默认 aster）；
  2. 只有 can_speak 的 Agent 能产出最终文本（P1）；
  3. 云端只出计划、不写正文（P2），工具结果必须带来源。
"""

import json
import re

ROLES = ("companion", "planner", "tool")
DEFAULT_SPEAKER = "aster"
MAX_PLAN_TOOLS = 3          # P4：一轮最多 3 个工具
MAX_QUERY_CHARS = 200       # Plan 里给工具的参数上限
MAX_PERSONA_HINT = 200      # persona_hint 只许追加一小段，不许盖主体
ID_RE = re.compile(r"^[a-z0-9_]{2,32}$")
TOOL_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")


class AgentSpec:
    """一个 Agent 的声明（来自 mods/<id>/AGENT.json 或灵魂里的 agents.<id>）。"""

    __slots__ = ("id", "role", "name", "persona_hint", "tools", "can_speak", "handoff")

    def __init__(self, id, role="tool", name="", persona_hint="", tools=(), can_speak=False,
                 handoff=DEFAULT_SPEAKER):
        self.id = id
        self.role = role
        self.name = name or id
        self.persona_hint = persona_hint or ""
        self.tools = list(tools or ())
        self.can_speak = bool(can_speak)
        self.handoff = handoff or DEFAULT_SPEAKER

    def to_dict(self):
        return {"id": self.id, "role": self.role, "name": self.name,
                "persona_hint": self.persona_hint, "tools": list(self.tools),
                "can_speak": self.can_speak, "handoff": self.handoff}

    def __repr__(self):
        return f"<AgentSpec {self.id} role={self.role} speak={self.can_speak} tools={len(self.tools)}>"


def parse_agent_decl(raw, mod_id=None):
    """把 AGENT.json 的原始字典校验成 AgentSpec。返回 (spec, errors)。

    宽松处：多余键忽略、tools 允许 "locate.city" 与 "locate/city" 两种写法；
    严格处：id 必须合法且与目录同名、role 必须在册、can_speak 必须是布尔语义。
    出错时不抛异常 —— 加载器要能"坏一个不炸一片"。
    """
    errors = []
    if not isinstance(raw, dict):
        return None, ["AGENT.json 必须是对象"]
    aid = str(raw.get("id") or mod_id or "").strip()
    if not ID_RE.match(aid):
        errors.append(f"id 不合法：{aid!r}（要 [a-z0-9_]{{2,32}}）")
    if mod_id and aid != mod_id:
        errors.append(f"id 与目录名不一致：{aid} != {mod_id}")
    role = str(raw.get("role") or "tool").strip().lower()
    if role not in ROLES:
        errors.append(f"role 必须是 {ROLES} 之一，收到 {role!r}")
        role = "tool"
    tools = raw.get("tools") or []
    if isinstance(tools, str):
        tools = [tools]
    clean_tools = []
    for t in tools:
        t = str(t or "").strip().replace("/", ".")
        if not t:
            continue
        if not TOOL_RE.match(t):
            errors.append(f"工具名不合法：{t!r}（要 namespace.action）")
            continue
        clean_tools.append(t)
    hint = str(raw.get("persona_hint") or "").strip()
    if len(hint) > MAX_PERSONA_HINT:
        hint = hint[:MAX_PERSONA_HINT]
        errors.append(f"persona_hint 超过 {MAX_PERSONA_HINT} 字，已截断")
    spec = AgentSpec(
        id=aid, role=role, name=str(raw.get("name") or "").strip(),
        persona_hint=hint, tools=clean_tools,
        can_speak=bool(raw.get("can_speak", False)),
        handoff=str(raw.get("handoff") or DEFAULT_SPEAKER).strip().lower() or DEFAULT_SPEAKER,
    )
    # 只有 companion 允许说话；planner/tool 声明了也不认（P1）
    if spec.can_speak and role != "companion":
        spec.can_speak = False
        errors.append(f"role={role} 不允许 can_speak，已忽略")
    return spec, errors


class AgentRegistry:
    """宿主手里的 Agent 名录：谁在、谁能干什么、最后谁来说。"""

    def __init__(self):
        self._specs = {}

    def add(self, spec, enabled=True):
        if spec is None:
            return False
        self._specs[spec.id] = (spec, bool(enabled))
        return True

    def get(self, aid):
        item = self._specs.get(aid)
        return item[0] if item else None

    def enabled(self):
        return [s for s, on in self._specs.values() if on]

    def ids(self):
        return sorted(self._specs)

    def speaker(self):
        """最终说话者：默认 aster；没有就取第一个能说话的 companion。"""
        aster = self.get(DEFAULT_SPEAKER)
        if aster and aster.can_speak:
            return aster
        for s in self.enabled():
            if s.can_speak:
                return s
        return None

    def capability_index(self):
        """工具名 -> 能用它的 Agent id 列表（宽：主体一眼看清谁能干什么）。"""
        index = {}
        for spec in self.enabled():
            for tool in spec.tools:
                index.setdefault(tool, []).append(spec.id)
        return index

    def route(self, tools):
        """按计划里要的工具，挑一个能覆盖最多的 Agent；一个都覆盖不了返回 None。"""
        want = [t for t in (tools or []) if t]
        if not want:
            return None
        best, best_hit = None, 0
        for spec in self.enabled():
            hit = sum(1 for t in want if t in spec.tools)
            if hit > best_hit:
                best, best_hit = spec, hit
        return best


# ---------------- Plan 契约（云端只出这个 JSON） ----------------

PLAN_KEYS = ("act", "tools", "query", "ask")
_ACT_ALIASES = ("act", "action", "do", "call")
_TOOLS_ALIASES = ("tools", "tool", "calls", "use")
_QUERY_ALIASES = ("query", "q", "input", "arg", "args")
_ASK_ALIASES = ("ask", "need", "clarify")


def plan_contract():
    """给云端看的契约说明（system 里拼它，测试里比对它）。"""
    return (
        "只输出一个 JSON 对象，不要解释、不要代码块：\n"
        '{"act": true/false, "tools": ["namespace.action"], "query": "给工具的参数", "ask": "as_is|clarify"}\n'
        f"tools 最多 {MAX_PLAN_TOOLS} 个；query 不超过 {MAX_QUERY_CHARS} 字；不确定要不要动手就 act=false。\n"
        "你不许写正文，正文由本地 Agent 生成。不许在 query 里编造事实，只能复述用户说过的话。"
    )


def _pick(d, names):
    for n in names:
        if n in d:
            return d[n]
    return None


def _strip_fences(text):
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.I)
    t = re.sub(r"\s*```$", "", t)
    return t.strip()


def parse_plan(text, allowed_tools=None, max_tools=MAX_PLAN_TOOLS):
    """解析云端 Plan。返回 (plan, errors)；解析不出来返回 (None, [...]).

    容错：代码块围栏、前后有废话、键名别名、tools 写成字符串。
    越权：申请了不在 allowed_tools 里的工具 → 丢掉该工具并记错（不整条拒绝）。
    """
    errors = []
    raw = _strip_fences(text)
    if not raw:
        return None, ["Plan 为空"]
    obj = None
    try:
        obj = json.loads(raw)
    except Exception:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            try:
                obj = json.loads(m.group(0))
            except Exception as e:
                errors.append(f"JSON 解析失败：{e}")
    if not isinstance(obj, dict):
        return None, errors or ["Plan 不是 JSON 对象"]

    act = _pick(obj, _ACT_ALIASES)
    if isinstance(act, str):
        act = act.strip().lower() in ("1", "true", "yes", "y", "是")
    act = bool(act)

    tools = _pick(obj, _TOOLS_ALIASES) or []
    if isinstance(tools, str):
        tools = [tools]
    clean = []
    for t in tools if isinstance(tools, (list, tuple)) else []:
        t = str(t or "").strip().replace("/", ".")
        if not t:
            continue
        if allowed_tools is not None and t not in allowed_tools:
            errors.append(f"越权工具：{t}")
            continue
        clean.append(t)
    if len(clean) > max_tools:
        errors.append(f"工具超过 {max_tools} 个，已截断")
        clean = clean[:max_tools]

    query = str(_pick(obj, _QUERY_ALIASES) or "").strip()
    if len(query) > MAX_QUERY_CHARS:
        errors.append(f"query 超过 {MAX_QUERY_CHARS} 字，已截断")
        query = query[:MAX_QUERY_CHARS]

    ask = str(_pick(obj, _ASK_ALIASES) or "as_is").strip().lower()
    if ask not in ("as_is", "clarify"):
        ask = "as_is"

    if not act:
        clean = []
    return {"act": act, "tools": clean, "query": query, "ask": ask}, errors


# ---------------- 守卫 ----------------

def guard_speak(spec, text):
    """P1：这个 Agent 能不能把这段文本说给用户。返回 (ok, reason)。"""
    if spec is None:
        return False, "说话者不存在"
    if not spec.can_speak:
        return False, f"{spec.id} 没有说话权（can_speak=false）"
    if not (text or "").strip():
        return False, "空文本"
    return True, ""


def guard_persona(spec, persona_text):
    """P3：切换 Agent 只能追加人格提示，不能替换主体 persona。

    返回要注入的提示（可以是空串）；不改动 persona 本体。
    """
    if spec is None or not spec.persona_hint:
        return ""
    base = (persona_text or "").strip()
    hint = spec.persona_hint.strip()
    if base and not base.startswith(hint):
        return f"（当前由 {spec.name} 应答，风格：{hint}）"
    return ""


def guard_tools(requested, allowed, max_tools=MAX_PLAN_TOOLS):
    """P4：工具白名单 + 数量上限。返回 (可用工具, 被拒工具)。"""
    allowed = set(allowed or ())
    ok, bad = [], []
    for t in requested or []:
        t = str(t or "").strip().replace("/", ".")
        if not t:
            continue
        (ok if t in allowed else bad).append(t)
    if len(ok) > max_tools:
        bad.extend(ok[max_tools:])
        ok = ok[:max_tools]
    return ok, bad
