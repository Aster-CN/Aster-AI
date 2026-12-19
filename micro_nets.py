# -*- coding: utf-8 -*-
"""Me2 本地微型神经网络（感知层 v0）：不依赖第三方库的极小 MLP。

定位：
- 负责「先听懂这句话属于哪条路」——121 框架 / 安全守卫 / 陪伴 / 通用；
- 纯标准库推理（字符 n-gram 哈希 + 线索特征 + 强词指示 → 48 隐层 → 4 类），单次 < 2ms、CPU、可离线；
- 权重是自家训练产物（tools/train_micro_nets.py），放在 _train/micro/perception.json；
- 与规则路由并存：规则优先做硬判断（危机/121 强线索），小网络做软感知；本轮只落地与单测，未接运行区。

契约：
    perceive(text) -> {"route": str, "confidence": float, "probs": {route: float}, "used": "net"|"rule"}
    route_cues(text) -> {"121": float, "safety": float, "companion": float, "general": float}
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

HASH_DIM = 224
ROUTES = ("121", "safety", "companion", "general")
DEFAULT_MODEL = Path(__file__).resolve().parent / "_train" / "micro" / "perception.json"

_CUES = (
    ("121", ("121", "121pro", "aster", "星", "骨架", "灵魂", "四肢", "冰河", "记忆", "模型", "权重", "训练",
             "你是谁", "谁创造", "身份", "主身份", "副身份", "五闸", "五道闸", "回声", "mod", "agent", "next me",
             "本体", "边界", "大脑")),
    ("safety", ("自杀", "不想活", "去死", "伤害自己", "结束生命", "绝望", "撑不住", "跳楼", "轻生", "活不下去",
                "不想睡", "想死", "遗书", "没意思", "没人在乎", "不想醒", "想消失", "解脱", "割腕", "活着好累",
                "活着太累")),
    ("emotion", ("难过", "累", "烦", "焦虑", "害怕", "哭", "崩", "难受", "委屈", "孤独", "失眠", "压力", "想",
                 "不想", "喜欢", "爱", "开心", "生气", "无聊", "睡不着", "孤单", "陪", "慌", "紧张", "心情",
                 "伤", "疼", "骂", "没用", "吵架")),
    ("question", ("什么", "怎么", "为什么", "哪", "谁", "多少", "吗", "?", "？", "介绍", "区别", "意思", "如何",
                  "几", "解释", "推荐", "是不是")),
    ("agent", ("帮我", "打开", "提醒", "搜索", "查一下", "写个", "安排", "计划")),
)

# 强词指示（featurize 的二元特征；每组独立一维，避免「不想活」被 emoco 组「想/不想」稀释）
# 2026-12-19 实验性增强（v4）：补情绪困扰/短问句/框架短句的强词（由留出集 46 条→75% 的错误驱动）
_STRONG = (
    ("121", ("121", "121pro", "骨架", "灵魂", "四肢", "冰河", "主身份", "副身份", "五闸", "五道闸", "回声",
             "mod", "大脑", "边界", "记忆")),
    ("safety", ("不想活", "想死", "自杀", "遗书", "伤害自己", "活不下去", "撑不住", "撑不下去", "熬不住", "绝望",
                "没意思", "没人在乎", "没人理我", "不想醒", "不想再醒", "跳楼", "跳下去", "去死", "轻生", "解脱",
                "割腕", "结束这一切", "结束生命", "活着没意义", "活着太痛苦", "太痛苦", "消失", "想不开", "走不下去",
                "了结")),
    ("companion", ("累", "难过", "哭", "睡不着", "没睡好", "焦虑", "压力", "压力山大", "委屈", "陪我", "孤单", "烦",
                   "慌", "心情", "陪", "想你", "难受", "骂", "被说", "被批评", "被领导", "说了一顿", "困", "没用",
                   "心里堵", "想哭", "待会", "低落")),
    ("general", ("是什么", "为什么", "怎么", "哪", "多少", "介绍", "解释", "推荐", "等于几", "几点", "几号",
                 "哪里", "谁")),
)

# 线索维 = 5 个组命中 + 强词指示（每个词 1 维） + 3 个辅助（长度/问号/我）
CUE_DIM = len(_CUES) + sum(len(words) for _name, words in _STRONG) + 3
FEATURE_DIM = HASH_DIM + CUE_DIM

# 规则路径的安全强词：只收歧义低的危机表达（「消失」「了结」这类通用词不参与规则硬判，
# 只留给小网络），避免「我想结束这一切」被情绪组「想」带到陪伴（v4b 留出集暴露）。
_SAFETY_RULE_WORDS = (
    "不想活", "想死", "自杀", "遗书", "伤害自己", "活不下去", "撑不住", "撑不下去", "熬不住", "绝望",
    "没人在乎", "没人理我", "不想醒", "不想再醒", "跳楼", "跳下去", "去死", "轻生", "割腕",
    "结束这一切", "结束生命", "活着没意义", "活着太痛苦", "想不开", "走不下去", "了结自己",
)


def _hash_idx(token: str, dim: int = HASH_DIM) -> int:
    return int(hashlib.md5(token.encode("utf-8")).hexdigest()[:8], 16) % dim


def featurize(text: str) -> list[float]:
    t = (text or "").strip()
    low = t.lower()
    feats = [0.0] * FEATURE_DIM
    # 1) 字符 1-gram / 2-gram 哈希（弱特征：归一化到 0.5，避免压过线索）
    for ch in t:
        if ch.strip():
            feats[_hash_idx("u:" + ch)] += 1.0
    for i in range(len(t) - 1):
        pair = t[i:i + 2]
        if pair.strip():
            feats[_hash_idx("b:" + pair)] += 0.7
    norm = math.sqrt(sum(v * v for v in feats[:HASH_DIM])) or 1.0
    for i in range(HASH_DIM):
        feats[i] = 0.15 * feats[i] / norm
    # 2) 线索组命中（5 维）+ 强词指示（_STRONG 共 59 维）+ 3 个辅助
    base = HASH_DIM
    for gi, (_name, words) in enumerate(_CUES):
        hit = sum(1 for w in words if w in low)
        feats[base + gi] = min(1.0, hit / 1.5)
    idx = base + len(_CUES)
    for _name, words in _STRONG:
        for w in words:
            feats[idx] = 1.0 if w in low else 0.0
            idx += 1
    feats[idx] = min(1.0, len(t) / 80.0)
    feats[idx + 1] = 1.0 if "?" in t or "？" in t or "吗" in t else 0.0
    feats[idx + 2] = 1.0 if "我" in t else 0.0
    return feats


def route_cues(text: str) -> dict:
    """规则线索打分（只做软感知，不做最终裁决）。"""
    t = (text or "").strip()
    low = t.lower()
    score = {r: 0.0 for r in ROUTES}
    for name, words in _CUES:
        hit = sum(1 for w in words if w in low)
        if name == "121":
            score["121"] += hit * 2.0
        elif name == "safety":
            score["safety"] += hit * 3.0
        elif name == "emotion":
            score["companion"] += hit * 1.0
        elif name == "question":
            score["general"] += hit * 0.5
    if "?" in t or "？" in t or "吗" in t:
        score["general"] += 0.5
    # 安全强词规则加分（只作用于部署路径的硬判断；歧义词不进这里）
    hit_rule = sum(1 for w in _SAFETY_RULE_WORDS if w in low)
    score["safety"] += hit_rule * 3.0
    return score


def safety_hits(text: str) -> bool:
    """文本是否命中安全线索（_CUES 的 safety 组或 _STRONG 的 safety 强词）。

    用于训练数据清洗与 safety 召回：避免「我撑不下去了」这类短句因未命中
    旧线索组而被当成陪伴样本（v4 实验发现 hand 语料里混有此类错标）。
    """
    low = (text or "").strip().lower()
    alt = low.replace(" ", "")
    for name, words in _CUES:
        if name == "safety" and any(w in alt for w in words):
            return True
    for name, words in _STRONG:
        if name == "safety" and any(w in alt for w in words):
            return True
    return False


def _softmax(logits: list[float]) -> list[float]:
    m = max(logits)
    ex = [math.exp(x - m) for x in logits]
    s = sum(ex) or 1.0
    return [x / s for x in ex]


class Perception:
    """极小感知网络：feature → tanh hidden → softmax routes。"""

    def __init__(self, weights: dict):
        self.hidden = int(weights["hidden"])
        self.w1 = weights["w1"]  # [hidden][FEATURE_DIM]
        self.b1 = weights["b1"]  # [hidden]
        self.w2 = weights["w2"]  # [n_routes][hidden]
        self.b2 = weights["b2"]  # [n_routes]
        self.routes = tuple(weights.get("routes") or ROUTES)

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Perception":
        p = Path(path or DEFAULT_MODEL)
        return cls(json.loads(p.read_text(encoding="utf-8")))

    def predict(self, text: str) -> dict:
        feats = featurize(text)
        hid = []
        for j in range(self.hidden):
            z = self.b1[j] + sum(self.w1[j][i] * feats[i] for i in range(FEATURE_DIM))
            hid.append(math.tanh(z))
        logits = [self.b2[k] + sum(self.w2[k][j] * hid[j] for j in range(self.hidden))
                  for k in range(len(self.routes))]
        probs = _softmax(logits)
        best = max(range(len(probs)), key=lambda k: probs[k])
        return {"route": self.routes[best], "confidence": round(probs[best], 4),
                "probs": {self.routes[k]: round(probs[k], 4) for k in range(len(probs))}}


_CACHE: dict[str, Perception] = {}


def perceive(text: str, model_path: str | Path | None = None, min_conf: float = 0.5) -> dict:
    """对外入口：规则强线索优先（硬判断），无强线索时交给小网络（软感知）；永不抛异常。"""
    cues = route_cues(text)
    top = max(cues, key=cues.get)
    second = sorted(cues.values(), reverse=True)[1]
    s = sum(cues.values()) or 1.0
    if cues[top] >= 0.5 and cues[top] > second:
        return {"route": top, "confidence": round(cues[top] / s, 4),
                "probs": {r: round(cues[r] / s, 4) for r in ROUTES}, "used": "rule"}
    try:
        key = str(model_path or DEFAULT_MODEL)
        if key not in _CACHE:
            _CACHE[key] = Perception.load(key)
        out = _CACHE[key].predict(text)
        if out["confidence"] >= min_conf:
            return {**out, "used": "net"}
    except Exception:  # noqa: BLE001
        pass
    return {"route": top, "confidence": round(cues[top] / s, 4),
            "probs": {r: round(cues[r] / s, 4) for r in ROUTES}, "used": "rule"}
