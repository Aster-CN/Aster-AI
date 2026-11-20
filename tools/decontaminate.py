# -*- coding: utf-8 -*-
"""按污染规则清理一个 home 的记忆/事实/训练对/蒸馏语料。

默认只演算（dry-run），加 --apply 才真正写盘；写盘前自动备份成
    aster_cloud.db.bak-decon-YYYYmmdd_HHMMSS
    aster_memory.json.bak-decon-YYYYmmdd_HHMMSS
    training_data.jsonl.bak-decon-YYYYmmdd_HHMMSS

用法：
    python -B tools/decontaminate.py --home D:\\Aster_AI\\Aster_AI-code
    python -B tools/decontaminate.py --home D:\\Aster_AI\\Aster_AI-code --apply
    python -B tools/decontaminate.py --home ... --drop-question --drop-engineer
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_contamination as A  # noqa: E402

# 最小损伤：只删「事实错误 / 非人格内容 / 格式损坏」，其余一律不动
BASE_RULES = {"identity", "test-residue", "stale-capability", "mod-dump", "history-echo"}
EXTRA_RULES = {"fallback": "--drop-fallback", "event": "--drop-event",
               "long": "--drop-long", "markdown": "--drop-markdown",
               "engineer-meta": "--drop-engineer", "question-tail": "--drop-question",
               "short": "--drop-short", "meta-echo": "--drop-meta"}


def stamp():
    return time.strftime("%Y%m%d_%H%M%S")


def backup(path, tag):
    if os.path.exists(path):
        dst = f"{path}.bak-decon-{tag}"
        shutil.copy2(path, dst)
        return dst
    return None


def plan_db(home, drop_rules):
    db_path = os.path.join(home, "aster_cloud.db")
    con = sqlite3.connect("file:" + db_path.replace("\\", "/") + "?mode=ro", uri=True)
    facts = con.execute("SELECT id, content FROM facts ORDER BY id").fetchall()
    pairs = con.execute("SELECT id, user_text, ai_text FROM training_pairs ORDER BY id").fetchall()
    con.close()

    drop_facts, why_f = {}, {}
    for fid, content in facts:
        r = [x for x in A.rule_text(content) if x in drop_rules]
        if r:
            drop_facts[fid] = r
    for idx, first, item in A.dedupe_groups(
            [{"id": r[0], "content": r[1]} for r in facts], key=lambda x: x["content"]):
        drop_facts[item["id"]] = ["duplicate"]
        why_f[item["id"]] = f"dup of #{facts[first][0]}"

    drop_pairs, why_p = {}, {}
    for pid, u, a in pairs:
        r = [x for x in A.rule_text(a) if x in drop_rules]
        if r:
            drop_pairs[pid] = r
    for idx, first, item in A.dedupe_groups(
            [{"id": r[0], "u": r[1], "a": r[2]} for r in pairs],
            key=lambda x: (x["u"] or "") + "|" + (x["a"] or "")):
        drop_pairs[item["id"]] = ["duplicate"]
        why_p[item["id"]] = f"dup of #{pairs[first][0]}"
    return facts, pairs, drop_facts, drop_pairs, why_p


def plan_memory(home, drop_rules):
    path = os.path.join(home, "aster_memory.json")
    mem = json.load(open(path, encoding="utf-8"))
    rds = mem.get("recent_dialogs") or []
    keep, dropped = [], []
    prev_ai = ""
    for d in rds:
        a = (d.get("ai") or "").strip()
        r = [x for x in A.rule_text(a) if x in drop_rules]
        if a and a == prev_ai:
            r.append("echo-adjacent")
        if r:
            dropped.append({"user": (d.get("user") or "")[:40], "ai": a[:60], "rules": r})
        else:
            keep.append(d)
            prev_ai = a
    return mem, rds, keep, dropped


def plan_training(home, drop_rules):
    path = os.path.join(home, "training_data.jsonl")
    keep_lines, dropped = [], []
    for ln, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.strip()
        if not line:
            continue
        try:
            msgs = json.loads(line).get("messages") or []
        except Exception:
            dropped.append({"line": ln, "rules": ["bad-json"]})
            continue
        asst = next((m.get("content", "") for m in msgs if m.get("role") == "assistant"), "")
        r = [x for x in A.rule_text(asst) if x in drop_rules]
        if r:
            dropped.append({"line": ln, "rules": r, "ai": asst[:60]})
        else:
            keep_lines.append(line)
    return path, keep_lines, dropped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--apply", action="store_true")
    for flag in EXTRA_RULES.values():
        ap.add_argument(flag, action="store_true")
    args = ap.parse_args()
    home = os.path.abspath(args.home)
    drop_rules = set(BASE_RULES)
    for rule, flag in EXTRA_RULES.items():
        if getattr(args, flag.replace("--", "").replace("-", "_")):
            drop_rules.add(rule)

    print("home:", home, "| apply:", args.apply)
    print("drop rules:", sorted(drop_rules))

    facts, pairs, df, dp, why_p = plan_db(home, drop_rules)
    mem, rds, keep_rds, dropped_rds = plan_memory(home, drop_rules)
    tpath, keep_lines, dropped_lines = plan_training(home, drop_rules)

    print(f"\nfacts      : {len(facts)} -> {len(facts) - len(df)}  (drop {len(df)})")
    for fid, r in list(df.items())[:8]:
        print(f"   - #{fid} {','.join(r)} {why_p.get(fid, '')}")
    print(f"pairs      : {len(pairs)} -> {len(pairs) - len(dp)}  (drop {len(dp)})")
    for pid, r in list(dp.items())[:8]:
        print(f"   - #{pid} {','.join(r)} {why_p.get(pid, '')}")
    print(f"dialogs    : {len(rds)} -> {len(keep_rds)}  (drop {len(dropped_rds)})")
    for d in dropped_rds[:6]:
        print(f"   - {d['rules']} {d['ai']!r}")
    print(f"training   : {len(keep_lines) + len(dropped_lines)} -> {len(keep_lines)}  (drop {len(dropped_lines)})")
    for d in dropped_lines[:6]:
        print(f"   - line {d.get('line')} {d['rules']}")

    if not args.apply:
        print("\n(dry-run；加 --apply 才会写盘)")
        return

    tag = stamp()
    db_path = os.path.join(home, "aster_cloud.db")
    mem_path = os.path.join(home, "aster_memory.json")
    print("\nbackups:")
    print("  ", backup(db_path, tag))
    print("  ", backup(mem_path, tag))
    print("  ", backup(tpath, tag))

    con = sqlite3.connect(db_path)
    try:
        con.executemany("DELETE FROM facts WHERE id=?", [(i,) for i in df])
        con.executemany("DELETE FROM training_pairs WHERE id=?", [(i,) for i in dp])
        con.commit()
        left_f = con.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        left_p = con.execute("SELECT COUNT(*) FROM training_pairs").fetchone()[0]
        ok = con.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        con.close()

    mem["recent_dialogs"] = keep_rds[-50:]
    with open(mem_path, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=2)

    with open(tpath, "w", encoding="utf-8") as f:
        for line in keep_lines:
            f.write(line + "\n")

    print(f"\napplied: facts={left_f}, pairs={left_p}, dialogs={len(mem['recent_dialogs'])}, "
          f"training={len(keep_lines)}, integrity={ok}")


if __name__ == "__main__":
    main()
