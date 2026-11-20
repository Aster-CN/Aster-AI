# -*- coding: utf-8 -*-
"""清理云端事实库里的脏条目：事件问句、反向身份、完全重复；把「用户提到…」改写回陈述句。

用法:
    python tools/clean_facts.py aster_cloud.db --dry     # 只看要删/要改什么
    python tools/clean_facts.py aster_cloud.db           # 真改（写前自动备份）
"""
import os
import re
import shutil
import sqlite3
import sys
import time

EVENT = ("用户询问", "用户问了", "用户提到", "用户说", "用户觉得", "用户邀请",
         "AI回答", "AI表示", "用户称呼")
QUESTION = re.compile(r"(什么|怎么|如何|是否|为什么|多少|吗|呢|？|\?)")
# 说反了身份的条目：用户叫星（不是 Aster），Aster 才是星创造的 AI
INVERTED = (re.compile(r"用户的名字是\s*Aster"),
            re.compile(r"Aster\s*是\s*AI\s*的?\s*创造者"),
            re.compile(r"AI\s*的名字是\s*[「\"']?星[」\"']?"))


def norm(text):
    return re.sub(r"[^\w\u4e00-\u9fff]", "", text or "")


def judge(content):
    """-> (\"drop\"|\"rewrite\"|\"\", 原因或改写后的正文)"""
    c = (content or "").strip()
    for rx in INVERTED:
        if rx.search(c):
            return "drop", "反向"
    if c.startswith(EVENT) or "询问了" in c:
        return "drop", "事件"
    return "", ""


def plan(rows):
    """rows: [(id, content)] -> [(id, content, action, reason)]"""
    out = []
    seen = {}
    for fid, content in rows:
        action, note = judge(content)
        key = norm(content)
        if action == "drop":
            out.append((fid, content, "drop", note))
            continue
        if key and key in seen:
            out.append((fid, content, "drop", f"重复#{seen[key]}"))
            continue
        if key:
            seen[key] = fid
        if action == "rewrite":
            out.append((fid, content, "rewrite", note))
    return out


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    db = argv[1]
    dry = "--dry" in argv
    if not os.path.exists(db):
        print(f"没有这个库: {db}")
        return 2
    con = sqlite3.connect(db)
    rows = con.execute("SELECT id, content FROM facts ORDER BY id").fetchall()
    todo = plan(rows)
    drops = [t for t in todo if t[2] == "drop"]
    rewrites = [t for t in todo if t[2] == "rewrite"]
    print(f"facts 共 {len(rows)} 条：删除 {len(drops)}、改写 {len(rewrites)}")
    for fid, content, action, note in todo:
        if action == "drop":
            print(f"  删 #{fid} [{note}] {content}")
        else:
            print(f"  改 #{fid} [{note}] {content}  ->  {note}")
    if not todo:
        return 0
    if dry:
        print("（--dry：未改动）")
        return 0
    bak = f"{db}.bak-{time.strftime('%Y%m%d_%H%M%S')}"
    shutil.copy2(db, bak)
    print(f"备份: {bak}")
    cur = con.cursor()
    for fid, _, action, note in todo:
        if action == "drop":
            cur.execute("DELETE FROM facts WHERE id = ?", (fid,))
        else:
            cur.execute("UPDATE facts SET content = ? WHERE id = ?", (note, fid))
    con.commit()
    left = cur.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
    print(f"已删除 {len(drops)} 条、改写 {len(rewrites)} 条，facts 剩 {left} 条")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
