# -*- coding: utf-8 -*-
r"""把一个 home 整理成「可以给外人看的 DEMO 数据」。

做四件事（都不碰原始 home）：
1. 对话只留一小段可讲解的示范（身份 / 记忆 / 情绪 / 边界），其余清掉；
2. 事实库去掉实验痕迹（「测试」「验证」「用户正在…」这类），保留本体与 121-BM；
3. 启用全部四个 mod（net_read / locate / lang / web_bridge）；
4. **清空云端 api_key**，并在 soul 里标 `demo: true`——DEMO 包是要发给别人的。

    python -B tools\make_demo_data.py --home <便携版\data> --from <源 home> [--apply]
"""
import argparse
import json
import os
import re
import shutil
import sqlite3
import sys

DEMO_DIALOGS = [
    {"time": "2026-11-25 09:30:00", "user": "你是谁", "ai": "我是 Aster（星 AI）。"},
    {"time": "2026-11-25 09:30:20", "user": "你被谁创造", "ai": "星创造了我。星是 Aster 的创造者，我的名字也是星取的。"},
    {"time": "2026-11-25 09:30:45", "user": "121-BM 是什么", "ai": "121 是骨架：1 个 Python 主体、2 份 JSON、1 个 SQL 记忆库；B 是内嵌本地大脑，M 是 mod 层。"},
    {"time": "2026-11-25 09:31:10", "user": "我最近有点累", "ai": "累了就歇会儿，我在这儿。"},
    {"time": "2026-11-25 09:31:30", "user": "我更喜欢喝不加糖的美式", "ai": "记住了：不加糖的美式。"},
    {"time": "2026-11-25 09:31:50", "user": "你记得我喜欢喝什么吗", "ai": "记得，你说过「我更喜欢喝不加糖的美式」。"},
]
JUNK_FACT = re.compile(r"(测试|验证|调试|实验|用户正在|用户希望验证|日志|参数|接口|临时)")
KEEP_MODS = ["net_read", "locate", "lang", "web_bridge"]

BM_KNOW = ("Aster 的 121-BM（121-MB）架构：121 是骨架——1 个 Python 主体、2 份 JSON"
           "（灵魂、本地记忆）、1 个 SQL 记忆库；B 是内嵌本地大脑，M 是 mod 层。"
           "121-BM 是 121 的升级形态。")
BM_FACT = ("121-BM（也写作 121-MB）架构：121 是骨架——1 个 Python 主体、2 份 JSON（灵魂、本地记忆）、"
           "1 个 SQL 记忆库；B 是内嵌本地大脑（Aster:3B / Aster:3.5B，完全离线），M 是 mod 能力层"
           "（net_read、locate、lang 等）。121-BM 是 121 的升级形态。")


def plan(home, src):
    out = {"home": home, "src": src, "notes": [], "facts_drop": 0, "pairs_drop": 0}
    soul_path = os.path.join(home, "aster_soul.json")
    mem_path = os.path.join(home, "aster_memory.json")
    db_path = os.path.join(home, "aster_cloud.db")
    for p in (soul_path, mem_path, db_path):
        if not os.path.exists(p):
            out.setdefault("errors", []).append("缺文件：" + p)
    if out.get("errors"):
        return out
    with open(soul_path, encoding="utf-8") as f:
        soul = json.load(f)
    with open(mem_path, encoding="utf-8") as f:
        mem = json.load(f)
    if isinstance(soul.get("backends"), dict):
        c = soul["backends"].setdefault("cloud", {})
        c["api_key"] = ""
    soul["demo"] = True
    soul.setdefault("mods", {})["enabled"] = KEEP_MODS
    soul["active_backend"] = "local"
    mem["recent_dialogs"] = DEMO_DIALOGS
    kd = [x for x in (mem.get("knowledge_db") or []) if not str(x).startswith("Aster 的 121-BM")]
    mem["knowledge_db"] = [BM_KNOW] + kd[:4]      # DEMO 要能直答「121-BM 是什么」
    out.update({"soul": soul, "mem": mem, "soul_path": soul_path, "mem_path": mem_path, "db": db_path})
    return out


def apply(p):
    if p.get("errors"):
        return 1
    with open(p["mem_path"], "w", encoding="utf-8") as f:
        json.dump(p["mem"], f, ensure_ascii=False, indent=2)
    with open(p["soul_path"], "w", encoding="utf-8") as f:
        json.dump(p["soul"], f, ensure_ascii=False, indent=2)
    conn = sqlite3.connect(p["db"], timeout=5)
    try:
        rows = conn.execute("SELECT id, content FROM facts").fetchall()
        drop = [i for i, c in rows if JUNK_FACT.search(c or "")]
        if drop:
            conn.executemany("DELETE FROM facts WHERE id=?", [(i,) for i in drop])
        n = conn.execute("SELECT COUNT(*) FROM training_pairs").fetchone()[0]
        # DEMO 不带走实验期的训练对
        conn.execute("DELETE FROM training_pairs")
        # 补一条 121-BM 事实（记忆里没有就补，有就更新）
        conn.execute("DELETE FROM facts WHERE content LIKE '121-BM%'")
        conn.execute("INSERT OR IGNORE INTO facts (content, kind, importance, created_at, use_count) "
                     "VALUES (?, 'fact', 3, ?, 0)", (BM_FACT, "2026-11-25"))
        conn.commit()
        p["facts_drop"], p["pairs_drop"] = len(drop), n
    finally:
        conn.close()
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", required=True, help="便携版的 data 目录")
    ap.add_argument("--from", dest="src", default=None, help="源 home（缺省则不拷数据）")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    home = os.path.abspath(a.home)
    os.makedirs(home, exist_ok=True)
    if a.src:
        for name in ("aster_soul.json", "aster_memory.json", "aster_cloud.db"):
            s = os.path.join(a.src, name)
            if os.path.exists(s):
                shutil.copy2(s, os.path.join(home, name))
    p = plan(home, a.src)
    if p.get("errors"):
        print("✗", "；".join(p["errors"]))
        return 1
    print("== DEMO 数据 ==")
    print("  对话条数：%d（示范）" % len(DEMO_DIALOGS))
    print("  mod 启用：%s" % ", ".join(KEEP_MODS))
    print("  云端 api_key：已清空；soul.demo = true")
    if not a.apply:
        print("  （预演；加 --apply 执行）")
        return 0
    rc = apply(p)
    print("  清掉实验事实 %d 条、训练对 %d 条" % (p["facts_drop"], p["pairs_drop"]))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
