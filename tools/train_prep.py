# -*- coding: utf-8 -*-
"""语料体检 -> 去重 -> 导出 training_data.jsonl"""
import json
import os
import shutil
import sqlite3
import time

RUN = r"D:\Aster_AI\Aster_AI-code"
DB = os.path.join(RUN, "aster_cloud.db")
OUT = os.path.join(RUN, "training_data.jsonl")
MEM = os.path.join(RUN, "aster_memory.json")

BAD = ("人工智能", "AI助手", "语言模型", "帮助程序", "通义千问", "阿里云", "作为一个AI",
       "作为 AI", "我是AI", "您", "倾听", "如果你愿意", "我们可以聊聊", "情绪很正常",
       "有什么可以帮", "希望对你有帮助")

conn = sqlite3.connect(DB, timeout=10)
cur = conn.cursor()
total, uniq = cur.execute(
    "SELECT COUNT(*), COUNT(DISTINCT user_text) FROM training_pairs").fetchone()
print(f"总数 {total}，唯一 user_text {uniq}，重复 {total - uniq}")

# 1) 去重：同一句用户话只留最长的那条回答（信息量最大）
backup = os.path.join(RUN, f"aster_cloud.db.bak-{time.strftime('%Y%m%d_%H%M%S')}")
shutil.copy2(DB, backup)
print("备份:", os.path.basename(backup))

cur.execute("""DELETE FROM training_pairs WHERE id NOT IN (
    SELECT id FROM training_pairs t1 WHERE length(ai_text) = (
        SELECT MAX(length(ai_text)) FROM training_pairs t2
        WHERE t2.user_text = t1.user_text)
    GROUP BY user_text)""")
conn.commit()
total2, uniq2 = cur.execute(
    "SELECT COUNT(*), COUNT(DISTINCT user_text) FROM training_pairs").fetchone()
print(f"去重后：{total2} 条，唯一 {uniq2}")

# 2) 体检
stats = cur.execute("SELECT MIN(length(ai_text)), AVG(length(ai_text)), MAX(length(ai_text))"
                    " FROM training_pairs").fetchone()
print("回答长度 min/avg/max: %.0f / %.0f / %.0f" % stats)
noise = cur.execute("SELECT COUNT(*) FROM training_pairs WHERE ai_text LIKE '%您%'").fetchone()[0]
print("含「您」的:", noise)
by_b = cur.execute("SELECT backend, COUNT(*) FROM training_pairs GROUP BY backend").fetchall()
print("来源分布:", by_b)

# 3) 导出
try:
    persona = json.load(open(MEM, encoding="utf-8-sig")).get("persona") or ""
except Exception:
    persona = ""
rows = cur.execute("SELECT user_text, ai_text FROM training_pairs "
                   "WHERE quality >= 1 AND length(ai_text) >= 3 ORDER BY id").fetchall()
n = 0
bad_kw = ["人工智能", "AI助手", "语言模型", "帮助程序", "通义千问", "阿里云"]
with open(OUT, "w", encoding="utf-8") as f:
    for u, a in rows:
        if any(k in a for k in bad_kw):
            continue
        a = a.replace("您", "你").strip()          # 人格要求用「你」
        if len(a) < 8 or len(u) < 2:               # 太短的回答学不到东西
            continue
        f.write(json.dumps({"messages": [
            {"role": "system", "content": persona},
            {"role": "user", "content": u},
            {"role": "assistant", "content": a}]}, ensure_ascii=False) + "\n")
        n += 1
print(f"导出 {n} 条 -> {OUT} ({os.path.getsize(OUT)/1024:.0f} KB)")

# 4) 抽样给人看
import random
random.seed(3)
for u, a in random.sample(rows, 4):
    print("---")
    print("星:", u)
    print("Aster:", a.replace("\n", " ")[:110])
conn.close()
