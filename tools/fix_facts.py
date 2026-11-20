# -*- coding: utf-8 -*-
"""修记忆库里的反向事实与重复条目，补上本体常识。

用法：
    python tools/fix_facts.py <home> [--dry]

<home> 是含 aster_cloud.db / aster_memory.json 的目录（运行区根或某个 home 副本）。
写之前会把数据库与记忆文件备份成 *.bak-YYYYmmdd_HHMMSS；--dry 只看不改。
"""
import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime

# id -> (期望原文片段, 为什么删)：片段对不上就不动，避免误删
WRONG = {
    8: ("用户的名字是Aster", "反了：用户叫「星」"),
    9: ("Aster是AI的创造者", "反了：星才是创造者"),
    89: ("AI的名字是", "反了：AI 的名字是 Aster"),
    4: ("AI声称自己基于星的设计构建", "与 #2「AI自称基于星的设计构建…」重复"),
    38: ("用户Aster被AI称为", "把用户叫成了 Aster，反了"),
    46: ("名为", "AI 自称「星」，与「AI 叫 Aster」相反"),
    152: ("用户的名字是Aster", "反了：用户叫「星」"),
    153: ("用户的名字/称呼是 Aster", "反了：用户叫「星」"),
}

CANON = [
    ("用户叫「星」，是 Aster 的创造者。", "fact", 5),
    ("Aster 是星创造的陪伴型智能体，也叫星 AI，名字来自星。", "fact", 5),
    ("Aster 的混合模式：本地 Aster:3B 先起稿，云端只负责把措辞精修成 Aster 的语气。", "fact", 4),
    ("Aster 的本地大脑是自训的 Aster:3B v1.0.0（Qwen2.5 基座），完全离线运行。", "fact", 4),
    ("Aster 的 121 架构：1 个 Python 主体、1 份灵魂 json、1 份本地记忆 json、1 份 SQL 记忆库。", "fact", 4),
]

KD_OLD = "唯一的创造者"
KD_NEW = "Aster 只为星服务；星是 Aster 的创造者，Aster 的名字也来自星。"


def backup(path):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if os.path.exists(path):
        shutil.copy2(path, f"{path}.bak-{stamp}")


def fix_db(db, dry):
    con = sqlite3.connect(db)
    cur = con.cursor()
    removed = added = 0
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    for fid, (expect, why) in WRONG.items():
        row = cur.execute("select content from facts where id=?", (fid,)).fetchone()
        if not row:
            continue
        if expect not in row[0]:
            print(f"跳过 #{fid}（内容不符预期）: {row[0][:40]}")
            continue
        print(f"删除 #{fid}（{why}）: {row[0][:40]}")
        removed += 1
        if not dry:
            cur.execute("delete from facts where id=?", (fid,))
    for content, kind, imp in CANON:
        hit = cur.execute("select id from facts where content=?", (content,)).fetchone()
        if hit:
            print(f"已存在 #{hit[0]}: {content[:32]}")
            continue
        print(f"新增: {content[:40]}")
        added += 1
        if not dry:
            cur.execute(
                "insert or ignore into facts(content,kind,importance,created_at,last_used,use_count)"
                " values(?,?,?,?,?,0)", (content, kind, imp, now, now))
    if not dry:
        con.commit()
    total = cur.execute("select count(*) from facts").fetchone()[0]
    con.close()
    print(f"facts：删 {removed} 条、加 {added} 条，当前 {total} 条")
    return removed, added


def fix_memory(path, dry):
    with open(path, encoding="utf-8") as f:
        mem = json.load(f)
    kd = mem.get("knowledge_db", [])
    changed = 0
    for i, line in enumerate(kd):
        if not isinstance(line, str) or KD_OLD not in line:
            continue
        print(f"改写 knowledge_db[{i}]: {line[:40]} → {KD_NEW}")
        kd[i] = KD_NEW
        changed += 1
    if not changed:
        print("knowledge_db 无需改写")
        return 0
    if not dry:
        mem["knowledge_db"] = kd
        with open(path, "w", encoding="utf-8") as f:
            json.dump(mem, f, ensure_ascii=False, indent=2)
        print("已保存", path)
    return changed


def main(argv):
    home = argv[1] if len(argv) > 1 else os.getcwd()
    dry = "--dry" in argv
    db = os.path.join(home, "aster_cloud.db")
    mem = os.path.join(home, "aster_memory.json")
    for p in (db, mem):
        if not os.path.exists(p):
            print(f"缺少 {p}")
            return 2
    if dry:
        print("== 干跑，不改文件 ==")
    else:
        backup(db)
        backup(mem)
    fix_db(db, dry)
    fix_memory(mem, dry)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
