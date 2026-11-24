# -*- coding: utf-8 -*-
"""语言兼容 mod（P 线）

只做两件事：
1. `api_detect(text)` —— 判断一句话是中文还是英文（给别的 mod / 宿主用）；
2. `/语言` 命令 —— 说清楚当前支持哪些语言、判定规则是什么。

真正的「用哪种语言回答」由宿主注入 system（`agent_gui.AI_Agent._lang_directive`），
mod 不碰 prompt：这样换宿主（121mL 原生壳）时，规则还是同一份。
"""
import re

SUPPORTED = {"zh": "中文", "en": "English"}
PLAN = "中文、English 优先；其余语言按同一套规则逐批接入。"


def _counts(text):
    t = text or ""
    return (len(re.findall(r"[\u4e00-\u9fff]", t)), len(re.findall(r"[A-Za-z]", t)))


def detect(text):
    """返回 (code, confidence)：code 为空表示「不确定，保持默认」。"""
    cjk, latin = _counts(text)
    if cjk >= 2 and cjk >= latin:
        return "zh", min(1.0, round(cjk / max(2, cjk + latin), 2))
    if latin >= 3 and latin > cjk * 2:
        return "en", min(1.0, round(latin / max(3, cjk + latin), 2))
    return "", 0.0


def api_detect(ctx, text=""):
    code, conf = detect(text)
    return {"code": code, "name": SUPPORTED.get(code, ""), "confidence": conf,
            "supported": dict(SUPPORTED)}


def setup(ctx):
    ctx.log("lang", f"语言兼容已就绪：{', '.join(SUPPORTED.values())}")


def command(ctx, name, arg):
    if name != "/语言":
        return None
    code, conf = detect(arg or "")
    now = SUPPORTED.get(code, "（不确定，按中文处理）")
    return {
        "note": f"支持：{'、'.join(SUPPORTED.values())}",
        "context": ("【语言】支持 中文 / English。规则：汉字 ≥2 且不少于拉丁字母 → 中文；"
                    "拉丁字母 ≥3 且大于汉字两倍 → English；其余（表情、数字、单词）不猜，"
                    f"保持默认。{PLAN} 这句判成：{now}（把握 {conf}）。"),
    }
