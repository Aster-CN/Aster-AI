# -*- coding: utf-8 -*-
"""清理污染数据：recent_dialogs 里的退化回复/错误身份/复读副本，以及训练对里的复读答案。

用法：
    python tools/clean_history.py [记忆文件] [--db 云端库] [--dry]
默认作用在运行目录的 aster_memory.json 与 aster_cloud.db，改前自动备份（.bak-时间戳）。

「复读」指模型把上一轮自己的话原样再说一遍：这种回复一旦进了历史，
下一轮又会被当成「自己说过的话」学一遍，所以既要清掉存量，也要靠
agent_gui 的 _push_history/_recent_pairs 挡住增量。
"""
import io
import json
import os
import shutil
import sqlite3
import sys
import time

BAD_KEYWORDS = ("人工智能", "AI助手", "语言模型", "通义千问", "阿里云",
                "第一次遇到的人", "你刚才问")
KEEP_MIN = 4


def _same(a, b):
    """两句回复是否实质重复（逐字相同，或短句被长句整句包住）。"""
    x = (a or "").strip()
    y = (b or "").strip()
    if not x or not y:
        return False
    if x == y:
        return True
    short, long_ = (x, y) if len(x) <= len(y) else (y, x)
    return len(short) >= 8 and short in long_


def bad(ai):
    t = (ai or "").strip()
    if len(t) < KEEP_MIN:
        return True
    if t.strip("。，、…！？!?") in ("星", "Aster", "aster"):
        return True
    return any(k in t for k in BAD_KEYWORDS)


def split(items):
    """分出（保留，清理）两组：坏回复 + 紧挨着的复读副本。"""
    kept, dropped = [], []
    for item in items:
        ai = item.get("ai")
        if bad(ai):
            dropped.append(item)
        elif kept and _same(ai, kept[-1].get("ai")):
            dropped.append(item)
        else:
            kept.append(item)
    return kept, dropped


def show(title, dropped):
    for it in dropped:
        user = (it.get("user") or "")[:24] if isinstance(it, dict) else ""
        ai = (it.get("ai") or "")[:34] if isinstance(it, dict) else str(it)[:34]
        print("  - %s用户=%r AI=%r" % (title, user, ai))


def clean_memory(path, dry):
    with io.open(path, encoding="utf-8") as f:
        mem = json.load(f)
    rd = mem.get("recent_dialogs", [])
    kept, dropped = split(rd)
    print("[记忆] 共 %d 条，保留 %d，清理 %d" % (len(rd), len(kept), len(dropped)))
    show("记忆", dropped)
    if dry or not dropped:
        return 0
    shutil.copy2(path, path + ".bak-" + time.strftime("%Y%m%d_%H%M%S"))
    mem["recent_dialogs"] = kept
    tmp = path + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    print("[记忆] 已写回", path)
    return len(dropped)


def clean_pairs(db, dry):
    if not os.path.exists(db):
        print("[训练对] 找不到", db)
        return 0
    conn = sqlite3.connect(db, timeout=10)
    cur = conn.cursor()
    rows = cur.execute("SELECT id, user_text, ai_text FROM training_pairs "
                       "ORDER BY id").fetchall()
    gone, last_ai = [], ""
    for rid, user_text, ai_text in rows:
        ai = (ai_text or "").strip()
        reason = None
        if bad(ai):
            reason = "坏回复"
        elif (user_text or "").strip() and _same(ai, user_text):
            reason = "把用户的话当回答"
        elif last_ai and _same(ai, last_ai):
            reason = "紧挨着的复读"
        if reason:
            gone.append((rid, reason, (user_text or "")[:24], ai[:34]))
        else:
            last_ai = ai
    print("[训练对] 共 %d 条，清理 %d" % (len(rows), len(gone)))
    for rid, reason, user_text, ai in gone:
        print("  - #%d %s 用户=%r AI=%r" % (rid, reason, user_text, ai))
    if dry or not gone:
        conn.close()
        return 0
    shutil.copy2(db, db + ".bak-" + time.strftime("%Y%m%d_%H%M%S"))
    cur.executemany("DELETE FROM training_pairs WHERE id=?", [(r[0],) for r in gone])
    conn.commit()
    conn.close()
    print("[训练对] 已清理", len(gone), "条")
    return len(gone)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    mem_path = args[0] if args else os.path.join(here, "aster_memory.json")
    db_path = os.path.join(here, "aster_cloud.db")
    if "--db" in sys.argv:
        db_path = sys.argv[sys.argv.index("--db") + 1]
    dry = "--dry" in sys.argv
    n = clean_memory(mem_path, dry)
    n += clean_pairs(db_path, dry)
    print(("预览（--dry），未写回。" if dry else "完成，共清理 %d 条。" % n))


if __name__ == "__main__":
    main()
