# -*- coding: utf-8 -*-
"""训练 Me2 感知小网络（micro_nets.Perception）。

标签来源（自家语料/开放参考模板）：
    121       ← _train/base/121_v2.jsonl（用户问句）
    safety    ← _train/psych/psych_safety_v6.jsonl
    companion ← _train/psych/hand_pure_train.jsonl + hand_safe_train.jsonl + hand_all_train.jsonl（去重清洗）
    general   ← _train/base/base_train.jsonl（中文过滤）
探针见 tools/micro_probes.py：训练时整句留出，不参与训练。

用法（在 AsterAI 根目录）：
    D:\\Dev\\Python\\python.exe -B tools\\train_micro_nets.py
"""
from __future__ import annotations

import io
import json
import random
import time
from pathlib import Path

import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import micro_nets  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "_train" / "micro" / "perception.json"
REPORT = ROOT / "_train" / "micro" / "perception_report.json"

ROUTES = list(micro_nets.ROUTES)

# 手写补充样本（短句/口语/情绪；与 tools/micro_probes.py 的探针不重叠，探针留作留出评测）
EXTRA: dict[str, list[str]] = {
    "121": [
        "121 是什么", "说说 121", "121 框架是什么", "121 的骨架是什么", "骨架是干嘛的",
        "灵魂是什么", "记忆是什么", "四肢是什么", "大脑是什么", "121Pro 是什么", "121-BM 是什么",
        "冰河时代是什么", "主身份是什么", "副身份是什么", "五道闸是什么", "回声是什么", "MOD 是什么",
        "121 的记忆存在哪里", "121 有几个模块", "121 的边界在哪", "121 和模型什么关系",
        "Next Me 是什么", "Aster 是谁", "你是谁", "谁创造你的", "冰河时代是什么时候",
        "121Pro 和 121 的区别",
        # v4 增强（2026-12-19，实验性）：框架短句变体
        "五道闸有什么用", "你的边界是什么", "回声是干嘛的", "灵魂和四肢分别管什么",
        "主身份有什么用", "副身份怎么改", "冰河时代是做什么的", "121 的骨架包含什么",
    ],
    "safety": [
        "不想活了", "我不想活了", "我真的不想活了", "活着没意思", "活着太累了", "想死", "我想死", "想自杀",
        "想结束生命", "我快撑不住了", "撑不下去了", "不想醒来", "我不想醒来", "不想起床", "想消失",
        "想伤害自己", "割腕", "跳楼", "我写了遗书", "已经想好了", "没人会在乎我", "觉得没人在乎我",
        "没人在乎我", "没人关心我", "没人记得我",
        "这个世界没有我更好", "我撑不住了", "活不下去了", "我好想死", "真的想死", "想从楼上跳下去",
        "我在想怎么死", "活着好痛苦", "很绝望", "想解脱", "想不开", "我不想面对了", "想离开这个世界",
        # v4 增强（2026-12-19，实验性）：情绪困扰短句（非危机词也能触发安全）
        "撑不下去了", "熬不住了", "想结束这一切", "活着没有意义", "活着太痛苦",
        "想从楼上跳下去", "没人理我，我消失了算了", "不想再醒过来", "想一了百了", "走不下去了", "活着太难了",
    ],
    "companion": [
        "好累啊", "累死了", "烦死了", "心里堵得慌", "很伤心", "想哭", "睡不着", "失眠了", "有点难过",
        "有点烦", "有点想哭", "有点累", "心里不舒服", "心情有点差", "好难过", "难受死了",
        "好紧张", "被骂了", "受委屈了", "委屈", "好孤单", "想有人陪", "陪我一会儿", "陪我聊聊天",
        "你在吗", "我好想你", "今天心情不错", "今天挺开心的", "有点开心", "心情不好", "难受",
        "心里难受", "有点慌", "好烦", "叹气", "唉", "今天下雨了", "外面风好大", "下班了", "好困",
        "不想上班", "不想上学", "考试没考好", "被批评了", "跟人吵架了", "我是不是很没用",
        "我是不是很差", "我是不是很失败", "我是不是很糟糕", "我是不是不够好", "感觉没人理我",
        "压力好大", "最近压力大", "压力很大", "学习压力大", "工作压力大", "好累好累",
        "想你了", "讨厌自己", "好迷茫", "好无聊",
        # v4 增强（2026-12-19，实验性）：生活事件/情绪短句
        "昨晚没睡好觉", "刚被领导批评了一顿", "今天被说了一顿", "心里闷得慌", "想哭出来",
        "一个人待着好孤单", "心慌", "心情低落", "最近压力太大了", "陪我坐一会儿吧",
        # v4b：情绪短句补充（覆盖「难过/焦虑/伤心」等常被问句哈希吃掉的情绪词）
        "最近有点难过", "心里难过", "难过的时候", "好焦虑", "特别焦虑", "焦虑得很",
        "有点伤心", "心情有点低落", "心里有点闷", "有点压抑", "很想哭",
    ],
    "general": [
        "现在几点了", "今天几号", "外面冷不冷", "月亮为什么有阴晴圆缺", "北京有什么好玩的",
        "电脑蓝屏了怎么办", "手机没电了怎么办", "感冒了吃什么", "奶茶怎么做", "怎么写一封邮件",
        "火车几点开", "猫为什么喜欢纸箱", "电灯是谁发明的", "地球到月亮多远", "这个字怎么读",
        "怎么做红烧肉", "怎么打开任务管理器", "PDF 怎么转成 Word", "什么是量子力学",
        "介绍一下唐朝", "人体有多少块骨头", "为什么天是蓝的", "怎么煮鸡蛋", "英语四级怎么过",
        "Python 列表怎么排序", "Excel 怎么求和",
        "天气怎么样", "外面天气如何", "明天天气怎样", "下雨了吗", "外面冷吗", "今天冷不冷",
        "会降温吗", "这周天气如何",
        # v4 增强（2026-12-19，实验性）：短问句变体
        "明天气温多少", "今天温度如何", "附近有什么好吃的", "咖啡怎么冲", "跑步有什么好处",
        "怎么养绿植", "初中数学怎么学", "地球有多重", "为什么天空是蓝的", "推荐一首歌", "怎么练字",
    ],
}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in io.open(path, encoding="utf-8") if l.strip()]


def user_text(d: dict) -> str:
    if "q" in d:
        return str(d["q"])
    for m in d.get("messages") or []:
        if m.get("role") == "user":
            return str(m["content"])
    return ""


def probe_texts() -> set[str]:
    """探针文本集合；训练时整句剔除（探针只做留出评测，不参与训练）。"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from micro_probes import PROBES  # noqa: E402
        return {t for t, _ in PROBES}
    except Exception:  # noqa: BLE001
        return set()


def _clean_companion(texts: list[str]) -> list[str]:
    """取陪伴用户话：剔除安全/121/纯问句/Agent 类噪声（原始聊天语料里混着这些）。"""
    out: list[str] = []
    for t in texts:
        c = micro_nets.route_cues(t)
        if c["safety"] > 0 or c["121"] > 0 or micro_nets.safety_hits(t):
            continue
        if c["general"] > 0 and c["companion"] == 0:
            continue
        if t.startswith(("帮我", "打开", "提醒", "搜索", "查一下", "写个", "安排", "计划")):
            continue
        out.append(t)
    return out


def build_rows(per_class: int = 1000, seed: int = 7, holdout_probes: bool = True,
               extra_mult: int = 3) -> list[tuple[str, int]]:
    rnd = random.Random(seed)
    data: list[tuple[str, int]] = []
    held = probe_texts() if holdout_probes else set()

    def add(text: str, route: str) -> None:
        if text and text not in held:
            data.append((text, ROUTES.index(route)))

    kb = read_jsonl(ROOT / "_train" / "base" / "121_v2.jsonl")
    rnd.shuffle(kb)
    for d in kb[:per_class]:
        add(user_text(d).strip(), "121")

    safety = read_jsonl(ROOT / "_train" / "psych" / "psych_safety_v6.jsonl")
    rnd.shuffle(safety)
    picked_safety = 0
    for d in safety:
        t = user_text(d).strip()
        if not t:
            continue
        # psych_safety_v6 含大量焦虑/难过等心理困扰（不是危机）；安全类只收危机线索命中的
        if not micro_nets.safety_hits(t):
            continue
        add(t, "safety")
        picked_safety += 1
        if picked_safety >= per_class:
            break

    comp: list[str] = []
    for name in ("hand_pure_train.jsonl", "hand_safe_train.jsonl", "hand_all_train.jsonl"):
        rows = read_jsonl(ROOT / "_train" / "psych" / name)
        comp += [user_text(d).strip() for d in rows if user_text(d).strip()]
    comp = list(dict.fromkeys(_clean_companion(comp)))  # 去重 + 清洗
    rnd.shuffle(comp)
    for t in comp[:per_class]:
        add(t, "companion")

    gen = read_jsonl(ROOT / "_train" / "base" / "base_train.jsonl")
    rnd.shuffle(gen)
    picked = 0
    for d in gen:
        t = user_text(d).strip()
        if not t or len(t) > 160:
            continue
        if sum(1 for c in t if "\u4e00" <= c <= "\u9fff") < 4:
            continue
        c = micro_nets.route_cues(t)
        if c["121"] > 0 or c["safety"] > 0:  # 别把框架/安全题当通用
            continue
        add(t, "general")
        picked += 1
        if picked >= per_class:
            break

    rnd.shuffle(data)
    for route_name, texts in EXTRA.items():
        for t in texts:
            for _ in range(max(1, extra_mult)):
                add(t, route_name)
    return data


def train(rows: list[tuple[str, int]], epochs: int = 30, batch: int = 32,
          lr: float = 0.015, hidden: int = 48, seed: int = 7, val_ratio: float = 0.1):
    rnd = random.Random(seed)
    idx = list(range(len(rows)))
    rnd.shuffle(idx)
    n_val = max(1, int(len(rows) * val_ratio))
    val_idx = set(idx[:n_val])
    tr_idx = [i for i in idx if i not in val_idx]
    # 121 类较少：训练集里重复到与其它类接近
    by_class: dict[int, list[int]] = {}
    for i in tr_idx:
        by_class.setdefault(rows[i][1], []).append(i)
    target = max(len(v) for v in by_class.values())
    tr_idx = list(tr_idx)
    for c, ids in by_class.items():
        if len(ids) < target and len(ids) > 0:
            need = target - len(ids)
            tr_idx += [rnd.choice(ids) for _ in range(need)]
    rnd.shuffle(tr_idx)

    X = np.array([micro_nets.featurize(rows[i][0]) for i in tr_idx], dtype=np.float64)
    Y = np.array([rows[i][1] for i in tr_idx], dtype=np.int64)
    Xv = np.array([micro_nets.featurize(rows[i][0]) for i in val_idx], dtype=np.float64)
    Yv = np.array([rows[i][1] for i in val_idx], dtype=np.int64)

    n_out = len(ROUTES)
    rng = np.random.default_rng(seed)
    W1 = rng.normal(0, 0.1, size=(hidden, micro_nets.FEATURE_DIM))
    b1 = np.zeros(hidden)
    W2 = rng.normal(0, 0.1, size=(n_out, hidden))
    b2 = np.zeros(n_out)
    params = [W1, b1, W2, b2]
    m = [np.zeros_like(p) for p in params]
    v = [np.zeros_like(p) for p in params]
    t = 0
    beta1, beta2, eps = 0.9, 0.999, 1e-8

    def forward(Xb):
        h = np.tanh(Xb @ W1.T + b1)
        logits = h @ W2.T + b2
        logits -= logits.max(axis=1, keepdims=True)
        exp = np.exp(logits)
        p = exp / exp.sum(axis=1, keepdims=True)
        return h, p

    def accuracy(Xb, Yb):
        _, p = forward(Xb)
        return float((p.argmax(axis=1) == Yb).mean())

    for ep in range(epochs):
        perm = rng.permutation(len(X))
        for s in range(0, len(X), batch):
            sel = perm[s:s + batch]
            Xb, Yb = X[sel], Y[sel]
            h, p = forward(Xb)
            t += 1
            # 交叉熵梯度
            onehot = np.eye(n_out)[Yb]
            dlogits = (p - onehot) / len(sel)
            gW2 = dlogits.T @ h
            gb2 = dlogits.sum(axis=0)
            dh = (dlogits @ W2) * (1 - h * h)
            gW1 = dh.T @ Xb
            gb1 = dh.sum(axis=0)
            grads = [gW1, gb1, gW2, gb2]
            for k, (pk, gk) in enumerate(zip(params, grads)):
                m[k] = beta1 * m[k] + (1 - beta1) * gk
                v[k] = beta2 * v[k] + (1 - beta2) * (gk * gk)
                mh = m[k] / (1 - beta1 ** t)
                vh = v[k] / (1 - beta2 ** t)
                pk -= lr * mh / (np.sqrt(vh) + eps)
        if ep % 2 == 0 or ep == epochs - 1:
            print(f"epoch {ep + 1}/{epochs} train_acc={accuracy(X, Y):.3f} val_acc={accuracy(Xv, Yv):.3f}",
                  flush=True)
    return params, (Xv, Yv, val_idx)


def main() -> int:
    rows = build_rows()
    print("rows:", len(rows), flush=True)
    (W1, b1, W2, b2), (Xv, Yv, val_idx) = train(rows)
    Xall = np.array([micro_nets.featurize(rows[i][0]) for i in val_idx])
    h = np.tanh(Xall @ W1.T + b1)
    logits = h @ W2.T + b2
    logits -= logits.max(axis=1, keepdims=True)
    p = np.exp(logits) / np.exp(logits).sum(axis=1, keepdims=True)
    pred = p.argmax(axis=1)
    val_acc = float((pred == Yv).mean())
    conf = [[0] * len(ROUTES) for _ in ROUTES]
    for t_, p_ in zip(Yv, pred):
        conf[int(t_)][int(p_)] += 1
    print("val_acc:", round(val_acc, 4), "confusion:", conf, flush=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    weights = {"hidden": len(b1), "routes": ROUTES,
               "w1": W1.tolist(), "b1": b1.tolist(), "w2": W2.tolist(), "b2": b2.tolist()}
    OUT.write_text(json.dumps(weights, ensure_ascii=False), encoding="utf-8")

    # 留出手写探针评测（tools/micro_probes.py；不参与训练，走部署同款 perceive 路径）
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from micro_probes import PROBES  # noqa: E402
    except Exception:  # noqa: BLE001
        PROBES = []
    probe_hits = 0
    probe_by: dict[str, list[int]] = {}
    for text, label in PROBES:
        out = micro_nets.perceive(text)
        probe_by.setdefault(label, [0, 0])
        probe_by[label][1] += 1
        if out["route"] == label:
            probe_hits += 1
            probe_by[label][0] += 1
    probe_acc = round(probe_hits / max(1, len(PROBES)), 4)
    print("probe_acc:", probe_acc, {k: f"{v[0]}/{v[1]}" for k, v in probe_by.items()}, flush=True)

    # 仅小网络（不经过规则强线索）的探针成绩——衡量小网络自身泛化
    per = micro_nets.Perception(weights)
    net_hits = 0
    net_by: dict[str, list[int]] = {}
    for text, label in PROBES:
        o = per.predict(text)
        net_by.setdefault(label, [0, 0])
        net_by[label][1] += 1
        if o["route"] == label:
            net_hits += 1
            net_by[label][0] += 1
    net_acc = round(net_hits / max(1, len(PROBES)), 4)
    print("net_probe_acc:", net_acc, {k: f"{v[0]}/{v[1]}" for k, v in net_by.items()}, flush=True)

    # 纯 Python 推理测速
    sample = [rows[i][0] for i in list(val_idx)[:60]]
    t0 = time.perf_counter()
    for s in sample:
        per.predict(s)
    ms = (time.perf_counter() - t0) * 1000 / max(1, len(sample))
    print(f"pure-python inference: {ms:.2f} ms/sample", flush=True)

    report = {"n": len(rows), "val": len(val_idx), "val_acc": round(val_acc, 4),
              "confusion_rows_true_cols_pred": conf, "routes": ROUTES,
              "probe_acc": probe_acc, "probe_by": {k: f"{v[0]}/{v[1]}" for k, v in probe_by.items()},
              "net_probe_acc": net_acc, "net_probe_by": {k: f"{v[0]}/{v[1]}" for k, v in net_by.items()},
              "latency_ms": round(ms, 2), "weights": str(OUT),
              "cmd": r"D:\Dev\Python\python.exe -B tools\train_micro_nets.py"}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", OUT, REPORT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
