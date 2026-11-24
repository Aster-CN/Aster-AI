# -*- coding: utf-8 -*-
"""语言兼容 mod（P 线）—— 语言判断与回答语言规则全在这里。

主体（`agent_gui.AI_Agent`）只通过统一调用口 `ModManager.api("lang", <action>, ...)` 使用，
不复制任何判断逻辑：mod 被禁用/卸载时主体按默认（中文）处理。

公开 API（端口契约，v1 稳定）：

| action | 入参 | 返回 |
|---|---|---|
| `detect` | `text` | `{"code": "zh"\|"en"\|"", "name": str, "confidence": float, "supported": dict}` |
| `directive` | `lang` | `{"lang": str, "text": str}`（中文/空返回空串） |
| `check` | `reply`, `lang` | `{"ok": bool, "reason": str}` |
| `status` | — | `{"version": str, "api": int, "supported": dict, "rules": str}` |

约定：不抛异常给调用方（内部兜底成空结果）；不碰 prompt、不碰网络、不写记忆。
"""
import re

VERSION = "1.0.0"
API = 1

SUPPORTED = {"zh": "中文", "en": "English"}
PLAN = "中文、English 优先；其余语言按同一套规则逐批接入。"

EN_DIRECTIVE = ("【语言】用户这句话是英文：请用英文回答（English，1~2 short sentences），"
                "保持同样的陪伴语气，不要用客服腔。")

RULES = ("汉字 ≥2 且不少于拉丁字母 → 中文；拉丁字母 ≥3 且大于汉字两倍 → English；"
         "表情、数字、单词不猜，保持默认。名字混在中文里（「你好，Aster」）判中文；"
         "只喊名字（Aster）不算说英文。")


def _clean(text):
    """去掉名字再计数：名字不算「说了英文」。"""
    t = text or ""
    t = re.sub(r"(?i)\baster\b", " ", t)
    return t


def detect(text):
    """返回 (code, confidence)；code 为空表示「不确定，保持默认」。"""
    t = (text or "").strip()
    if re.fullmatch(r"(?i)\s*aster\s*", t):
        return "", 0.0
    t = _clean(t)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", t))
    latin = len(re.findall(r"[A-Za-z]", t))
    if cjk >= 2 and cjk >= latin:
        return "zh", min(1.0, round(cjk / max(2, cjk + latin), 2))
    if latin >= 3 and latin > cjk * 2:
        return "en", min(1.0, round(latin / max(3, cjk + latin), 2))
    return "", 0.0


def directive(lang):
    return {"lang": lang or "", "text": EN_DIRECTIVE if lang == "en" else ""}


def check(reply, lang):
    t = reply or ""
    if not lang:
        return {"ok": True, "reason": "未判出语言，不约束"}
    cjk = len(re.findall(r"[\u4e00-\u9fff]", t))
    latin = len(re.findall(r"[A-Za-z]", t))
    if lang == "en":
        ok = latin >= 3 and cjk <= max(2, latin // 3)
        return {"ok": ok, "reason": "" if ok else "英文回合答了中文（或汉字过多）"}
    if lang == "zh":
        ok = cjk >= 2
        return {"ok": ok, "reason": "" if ok else "中文回合没有汉字"}
    return {"ok": True, "reason": "该语言未接入，不约束"}


# ---- mod 端口：每个 action 一个 api_* 函数，异常不外抛 ----
def api_detect(ctx=None, text=""):
    code, conf = detect(text)
    return {"code": code, "name": SUPPORTED.get(code, ""), "confidence": conf,
            "supported": dict(SUPPORTED)}


def api_directive(ctx=None, lang=""):
    return directive(lang)


def api_check(ctx=None, reply="", lang=""):
    return check(reply, lang)


def api_status(ctx=None):
    return {"version": VERSION, "api": API, "supported": dict(SUPPORTED), "rules": RULES}


def setup(ctx):
    ctx.log("lang", f"语言兼容 v{VERSION} 已就绪：{', '.join(SUPPORTED.values())}")


def command(ctx, name, arg):
    if name != "/语言":
        return None
    code, conf = detect(arg or "")
    now = SUPPORTED.get(code, "（不确定，按中文处理）")
    st = api_status(ctx)
    return {
        "note": f"语言兼容 v{st['version']}｜支持：{'、'.join(st['supported'].values())}",
        "context": (f"【语言】{st['rules']} {PLAN} 这句判成：{now}（把握 {conf}）。"),
    }
