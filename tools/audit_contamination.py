# -*- coding: utf-8 -*-
"""只读审计：把 home 里的记忆/事实/训练对/蒸馏语料按「污染规则」分类计数。

不做任何修改；只打印报表，或把报表写成 JSON。

用法：
    python -B tools/audit_contamination.py                 # 审计脚本所在目录（=home）
    python -B tools/audit_contamination.py --home D:\\Aster_AI\\Aster_AI-code
    python -B tools/audit_contamination.py --json report.json --samples 3
"""
import argparse
import json
import os
import re
import sqlite3
import sys

# ---------------------------------------------------------------- 规则

IDENTITY_BAD = [
    r"用户的名字是\s*Aster",
    r"Aster\s*是\s*AI\s*的?\s*创造者",
    r"AI\s*的名字是\s*[「\"']?星[」\"']?",
]
# 「用户希望/用户喜欢…」是正常偏好陈述，不算事件残留
EVENT_HEADS = ("用户询问", "用户问了", "用户提到", "用户说", "用户觉得",
               "用户邀请", "AI回答", "AI表示", "称呼用户为")
PREF_HEADS = ("用户希望", "用户喜欢", "用户想", "用户偏好")
MOD_DUMP_MARKS = ("🔎", "📰", "✅", "【今日新闻】", "【联网天气预报】",
                  "开放搜索，Bing 公开结果页", "检索于", "已取到", "条结果")
CAPABILITY_STALE = ("没有联网", "无法获取", "不能联网", "没有接入", "无法核实",
                    "没有实时", "不具备联网", "无法联网")
TEST_RESIDUE = ("测试", "mod的关键词", "关键词触发", "验证mod", "假设性问题",
                "验证 mod", "调试")
META_HINTS = ("记不清之前聊过什么", "就照实说", "只回一到两句", "不要用问句结尾",
              "不要以提问结尾", "别编", "从记忆里挑一条", "回答里要", "带上自己的名字",
              "不要把上一轮", "不要只回", "请用一句完整的话", "用一句自然的中文回答",
              "不要重复你上一轮", "不要照抄示例")
FALLBACK_REPLIES = ("嗯，我在。", "我在。", "嗯。", "好的。", "我在，星。", "我在这儿。")
QUESTION_TAIL = ("？", "?")
ENG_WORDS = ("token", "蒸馏", "训练", "语料", "架构", "开源", "版本", "接口",
             "搜索词", "查询词", "链路", "部署", "代码", "参数", "上下文", "模型")

RE_IDENTITY = re.compile("|".join(IDENTITY_BAD))


def norm(s):
    return re.sub(r"[^\w\u4e00-\u9fff]", "", (s or "").lower())


def squeeze(s):
    return re.sub(r"\s+", " ", (s or "").strip())


def rule_text(text):
    """对单段文本（fact / ai_text / assistant content）做通用规则判定。"""
    t = squeeze(text)
    hits = []
    if not t:
        return ["empty"]
    if len(t) < 6:
        hits.append("short")
    if len(t) > 300:
        hits.append("long")
    if RE_IDENTITY.search(t):
        hits.append("identity")
    if t.startswith(EVENT_HEADS) or "询问了" in t:
        hits.append("event")
    if any(k in t for k in CAPABILITY_STALE):
        hits.append("stale-capability")
    if any(k in t for k in TEST_RESIDUE):
        hits.append("test-residue")
    if any(k in t for k in META_HINTS):
        hits.append("meta-echo")
    if t in FALLBACK_REPLIES:
        hits.append("fallback")
    if any(k in t for k in MOD_DUMP_MARKS):
        hits.append("mod-dump")
    if t.startswith("用户:") or "\n用户:" in t:
        hits.append("history-echo")
    if "**" in t or "##" in t or "\n- " in t:
        hits.append("markdown")
    if sum(1 for k in ENG_WORDS if k in t) >= 3:
        hits.append("engineer-meta")
    if t.endswith(QUESTION_TAIL):
        hits.append("question-tail")
    return hits


def dedupe_groups(items, key):
    """返回重复项：同一归一化 key 出现多次的（保留第一条）。"""
    seen = {}
    dup = []
    for idx, it in enumerate(items):
        k = norm(key(it))
        if not k:
            continue
        if k in seen:
            dup.append((idx, seen[k], it))
        else:
            seen[k] = idx
    return dup


def counts(rules, total):
    ids = set()
    for v in rules.values():
        ids.update(v)
    return {"total": total, "polluted": len(ids), "clean": total - len(ids)}


# ---------------------------------------------------------------- 各库审计

def audit_facts(con, samples):
    rows = con.execute("SELECT id, content, kind FROM facts ORDER BY id").fetchall()
    rules = {}
    hits = []
    for fid, content, kind in rows:
        r = rule_text(content)
        if r:
            hits.append({"id": fid, "text": squeeze(content), "rules": r, "kind": kind})
            for x in r:
                rules.setdefault(x, []).append(fid)
    for idx, first, item in dedupe_groups(
            [{"id": r[0], "content": r[1]} for r in rows], key=lambda x: x["content"]):
        rules.setdefault("duplicate", []).append(item["id"])
        hits.append({"id": item["id"], "text": squeeze(item["content"]),
                     "rules": ["duplicate"], "dup_of": rows[first][0]})
    out = counts(rules, len(rows))
    out.update({"rules": {k: len(v) for k, v in rules.items()},
                "ids": {k: v for k, v in rules.items() if k != "long"},
                "samples": hits[:samples]})
    return out


def audit_pairs(con, samples):
    rows = con.execute("SELECT id, user_text, ai_text, backend FROM training_pairs ORDER BY id").fetchall()
    rules = {}
    hits = []
    for pid, u, a, backend in rows:
        r = rule_text(a)
        if r:
            hits.append({"id": pid, "user": squeeze(u), "ai": squeeze(a), "rules": r})
            for x in r:
                rules.setdefault(x, []).append(pid)
    for idx, first, item in dedupe_groups(
            [{"id": r[0], "user": r[1], "ai": r[2]} for r in rows],
            key=lambda x: (x["user"] or "") + "|" + (x["ai"] or "")):
        rules.setdefault("duplicate", []).append(item["id"])
        hits.append({"id": item["id"], "user": squeeze(item["user"]), "ai": squeeze(item["ai"]),
                     "rules": ["duplicate"], "dup_of": rows[first][0]})
    out = counts(rules, len(rows))
    out.update({"rules": {k: len(v) for k, v in rules.items()},
                "ids": rules, "samples": hits[:samples]})
    return out


def audit_memory(home, samples):
    path = os.path.join(home, "aster_memory.json")
    if not os.path.exists(path):
        return {"error": "missing"}
    mem = json.load(open(path, encoding="utf-8"))
    rds = mem.get("recent_dialogs") or []
    rules = {}
    hits = []
    for i, d in enumerate(rds):
        a = d.get("ai") or ""
        r = rule_text(a)
        if r:
            hits.append({"i": i, "user": squeeze(d.get("user")), "ai": squeeze(a), "rules": r})
            for x in r:
                rules.setdefault(x, []).append(i)
    # 相邻同答
    for i in range(1, len(rds)):
        prev, cur = squeeze(rds[i - 1].get("ai")), squeeze(rds[i].get("ai"))
        if prev and prev == cur:
            rules.setdefault("echo-adjacent", []).append(i)
            hits.append({"i": i, "ai": cur, "rules": ["echo-adjacent"]})
    kd = mem.get("knowledge_db") or []
    kd_rules = []
    for i, it in enumerate(kd):
        t = str(it.get("text") or it.get("content") or it) if isinstance(it, dict) else str(it)
        r = rule_text(t)
        if r:
            kd_rules.append({"i": i, "text": squeeze(t), "rules": r})
    return {"recent_dialogs": len(rds), "rules": {k: len(v) for k, v in rules.items()},
            "hits": hits[:samples], "knowledge_db": len(kd), "kd_hits": kd_rules}


def audit_training_data(home, samples):
    path = os.path.join(home, "training_data.jsonl")
    if not os.path.exists(path):
        return {"error": "missing"}
    rules = {}
    hits = []
    systems = {}
    total = 0
    with open(path, encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            total += 1
            try:
                o = json.loads(line)
            except Exception:
                rules.setdefault("bad-json", []).append(ln)
                continue
            msgs = o.get("messages") or []
            sys_txt = next((m.get("content", "") for m in msgs if m.get("role") == "system"), "")
            systems[hash(sys_txt)] = systems.get(hash(sys_txt), 0) + 1
            user = next((m.get("content", "") for m in msgs if m.get("role") == "user"), "")
            asst = next((m.get("content", "") for m in msgs if m.get("role") == "assistant"), "")
            r = rule_text(asst)
            if user and asst and norm(user) == norm(asst):
                r.append("user-eq-ai")
            if not user or not asst:
                r.append("missing-turn")
            if r:
                hits.append({"line": ln, "user": squeeze(user)[:60], "ai": squeeze(asst)[:80], "rules": r})
                for x in r:
                    rules.setdefault(x, []).append(ln)
    dup = dedupe_groups(
        [{"line": i + 1, "u": json.loads(l)["messages"]} for i, l in enumerate(
            [x for x in open(path, encoding="utf-8").read().splitlines() if x.strip()])],
        key=lambda x: json.dumps(x["u"], ensure_ascii=False))
    for idx, first, item in dup:
        rules.setdefault("duplicate", []).append(item["line"])
    out = counts(rules, total)
    out.update({"rules": {k: len(v) for k, v in rules.items()},
                "distinct_system_prompts": len(systems), "samples": hits[:samples]})
    return out


def fmt(res, title):
    print(f"\n=== {title} ===")
    if "error" in res:
        print("  !", res["error"])
        return
    for k, v in sorted(res.items()):
        if k in ("samples", "hits", "ids", "kd_hits"):
            continue
        print(f"  {k}: {v}")
    for h in res.get("samples") or res.get("hits") or []:
        print("   -", json.dumps(h, ensure_ascii=False)[:220])
    for h in res.get("kd_hits") or []:
        print("   kd-", json.dumps(h, ensure_ascii=False)[:220])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--json")
    ap.add_argument("--samples", type=int, default=4)
    args = ap.parse_args()
    home = os.path.abspath(args.home)
    print("home:", home)
    out = {}
    db_path = os.path.join(home, "aster_cloud.db")
    if os.path.exists(db_path):
        con = sqlite3.connect("file:" + db_path.replace("\\", "/") + "?mode=ro", uri=True)
        out["facts"] = audit_facts(con, args.samples)
        out["pairs"] = audit_pairs(con, args.samples)
        con.close()
    out["memory"] = audit_memory(home, args.samples)
    out["training_data"] = audit_training_data(home, args.samples)
    fmt(out.get("facts", {}), "facts")
    fmt(out.get("pairs", {}), "training_pairs")
    fmt(out.get("memory", {}), "aster_memory.json")
    fmt(out.get("training_data", {}), "training_data.jsonl")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print("\nreport ->", args.json)


if __name__ == "__main__":
    main()
