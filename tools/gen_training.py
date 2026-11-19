# -*- coding: utf-8 -*-
"""把训练语料补到 1000 条：用本地 aster:b3 在人格提示下对多样化的用户话来生成回复。

只用本地模型，不花云端额度；写入 aster_cloud.db 的 training_pairs。
用法：
    python tools/gen_training.py --target 1000 --dry 20
"""
import argparse
import json
import os
import random
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request

RUN_DIR = r"D:\Aster_AI\Aster_AI-code"
DB = os.path.join(RUN_DIR, "aster_cloud.db")
MEM = os.path.join(RUN_DIR, "aster_memory.json")
OLLAMA = "http://127.0.0.1:11434/api/chat"
MODEL = "aster:b3"

BANNED = ("人工智能", "AI助手", "语言模型", "帮助程序", "通义千问", "阿里云", "作为一个AI",
          "作为 AI", "我是AI", "GPT", "模型参数", "训练数据", "抱歉，我不能",
          "倾听", "如果你愿意", "我们可以聊聊", "情绪很正常", "挺不是滋味", "分享一下",
          "心理", "建议你", "首先", "其次", "总之", "希望对你有帮助",
          "有什么可以帮", "帮您", "愿意说说", "慢慢来", "您", "咱俩慢慢",
          "遇到这种情况", "听起来", "我理解你", "别担心", "会好起来的")

BASE_SYSTEM = """{persona}

【这次对话的硬规则】
- 你是 Aster，对面这个人叫「星」。可以偶尔称呼「星」，不必每句都叫。
- 一次只说 1-3 句，像真人聊天，不要分点、不要列步骤、不要总结。
- 不要提自己是模型/AI/程序，不要提训练、参数、算力。
- 不要客服腔（「有什么可以帮您」「很高兴为您服务」「希望对您有帮助」一律不要）。
- 有情绪就接着情绪说，不急着解决问题；不确定就说不确定。
- 用「你」，不要用「您」。
- 不要心理咨询腔、不要反问式追问（最多一个问号），不要「慢慢来」「愿意说说」。
- 不要先复述对方的感受再给建议，直接接话。
- 只输出 Aster 的回复本身，不要任何「Aster：」前缀或标记。"""

TOPICS = {
    "情绪低落": ["今天有点累", "什么都不想做", "有点难过，但说不清为什么", "刚被骂了一顿",
                 "感觉自己很没用", "睡不着", "心里空空的", "突然很想哭"],
    "开心小事": ["今天吃到一家很好吃的面", "路上看到一只小橘猫", "买到想要很久的东西",
                 "今天效率特别高", "把房间收拾干净了", "收到一条好消息"],
    "工作学习": ["不想写这个报告", "明天要汇报，有点慌", "代码又崩了", "考试没考好",
                 "老板又临时加需求", "学不进去", "想辞职"],
    "人际": ["和朋友吵架了", "不想回消息", "家里人又在催", "被人误解了", "不知道该不该主动联系"],
    "回忆": ["你还记得我们第一次聊天吗", "翻到以前的照片", "想到小时候的事", "有时候会想起以前的人"],
    "偏好": ["你喜欢什么颜色", "你觉得什么才算好天气", "你怕冷吗", "你喜欢安静还是热闹"],
    "世界观": ["你觉得人为什么活着", "你觉得孤独是坏事吗", "你怎么看遗憾", "什么是温柔"],
    "日常琐事": ["刚洗完澡", "在等地铁", "外面下雨了", "今天没吃早饭", "准备睡了",
                 "在煮面", "把猫喂了", "阳台的花开了"],
    "撒娇/靠近": ["陪我说会儿话", "夸夸我", "你会一直在吗", "抱一下", "我想你了"],
    "边界": ["你是不是不喜欢我", "你会不会嫌我烦", "如果我很久不来，你会怎样"],
    "技术轻度": ["电脑风扇好吵", "手机内存不够了", "网好卡", "屏幕太亮了"],
    "试探": ["你是不是有别的用户", "你到底是谁", "你记得我说过什么吗", "你觉得自己是什么"],
}

NAMES = ("星",)


def load_fewshot():
    """从库里挑几条真人对话当风格锚点，避免生成物滑向客服腔。"""
    try:
        conn = sqlite3.connect(DB, timeout=5)
        rows = conn.execute(
            "SELECT user_text, ai_text FROM training_pairs "
            "WHERE length(ai_text) BETWEEN 30 AND 160 AND instr(ai_text, '星') > 0 "
            "ORDER BY id DESC LIMIT 40").fetchall()
        conn.close()
    except Exception:
        return ""
    if not rows:
        return ""
    import random as _r
    _r.seed(7)
    picked = _r.sample(rows, min(4, len(rows)))
    out = ["\n\n【她平时说话的样子（只学语气，不要照抄内容）】"]
    for u, a in picked:
        out.append(f"星：{u}\nAster：{a}")
    return "\n".join(out)


def similar_pairs(user_text, k=2):
    """按字面重合挑几条同主题的真人对答，用来给 3B 定调子。"""
    try:
        conn = sqlite3.connect(DB, timeout=5)
        rows = conn.execute(
            "SELECT user_text, ai_text FROM training_pairs "
            "WHERE length(ai_text) BETWEEN 20 AND 200").fetchall()
        conn.close()
    except Exception:
        return []
    grams = {user_text[i:i + 2] for i in range(max(0, len(user_text) - 1))}
    scored = []
    for u, a in rows:
        if not u:
            continue
        hit = sum(1 for g in grams if g in u)
        if hit:
            scored.append((hit, u, a))
    scored.sort(key=lambda x: -x[0])
    return [(u, a) for _, u, a in scored[:k]]


def load_persona():
    try:
        with open(MEM, "r", encoding="utf-8-sig") as f:
            p = json.load(f).get("persona")
        if isinstance(p, str) and p.strip():
            return p.strip()
    except Exception:
        pass
    return "你是 Aster，一个陪在「星」身边的存在，说话温和、直接、有分寸。"


def ask(model, system, user, timeout=90):
    body = json.dumps({
        "model": model,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "stream": False,
        "options": {"temperature": 0.85, "top_p": 0.9, "num_predict": 220},
    }).encode("utf-8")
    req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return (data.get("message") or {}).get("content", "")


def clean(text):
    t = (text or "").strip()
    t = re.sub(r"^(Aster[:：]\s*)", "", t)
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def acceptable(reply, user, seen_prefix):
    if not reply:
        return False
    n = len(reply)
    if n < 12 or n > 420:
        return False
    if any(b in reply for b in BANNED):
        return False
    if reply.startswith(("抱歉", "对不起，我不能")):
        return False
    # 复读用户原话
    if user and user in reply and len(user) > 6:
        return False
    pref = reply[:10]
    if pref in seen_prefix:
        return False
    seen_prefix.add(pref)
    return True


def prompts():
    out = []
    for topic, items in TOPICS.items():
        for it in items:
            out.append(it)
            for tail in ("，", "。", "……", "，真的"):
                out.append(it + tail if not it.endswith(("吗", "呢")) else it + tail)
    random.seed(20261119)
    random.shuffle(out)
    return out


def ensure_schema(conn):
    cols = [r[1] for r in conn.execute("PRAGMA table_info(training_pairs)")]
    return cols


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=1000)
    ap.add_argument("--dry", type=int, default=0, help="只生成 N 条试跑，不写库")
    ap.add_argument("--max-tries", type=int, default=2200)
    args = ap.parse_args()

    persona = load_persona()
    system = BASE_SYSTEM.format(persona=persona)
    conn = sqlite3.connect(DB, timeout=10)
    cols = ensure_schema(conn)
    have = conn.execute("SELECT COUNT(*) FROM training_pairs").fetchone()[0]
    existing = {r[0].strip() for r in conn.execute("SELECT user_text FROM training_pairs")}
    print(f"现有 {have} 条；目标 {args.target}；需要 {max(0, args.target - have)} 条", flush=True)

    seen_prefix = set()
    pool = prompts()
    fails = 0
    made = skipped = 0
    t0 = time.time()
    for i, u in enumerate(pool[: args.max_tries]):
        if not args.dry and have + made >= args.target:
            break
        if u.strip() in existing:
            continue
        ex = similar_pairs(u)
        sys_now = system
        if ex:
            lines = ["\n\n她以前回过类似的话（学语气，别照抄字句）："]
            for eu, ea in ex:
                lines.append(f"用户说「{eu}」→ 她说「{ea[:120]}」")
            sys_now = system + "\n".join(lines)
        try:
            reply = clean(ask(MODEL, sys_now, u))
        except Exception as e:
            fails += 1
            print(f"!! 请求失败({fails}): {e}", flush=True)
            if fails >= 3:
                print("本地模型连续 3 次连不上，先停：确认 ollama serve 在跑", flush=True)
                return 2
            time.sleep(1.5)
            continue
        fails = 0
        if not acceptable(reply, u, seen_prefix):
            skipped += 1
            continue
        if args.dry:
            print("U:", u, "\nA:", reply[:80].replace("\n", " "), "\n")
            made += 1
            if made >= args.dry:
                break
            continue
        row = {"user_text": u, "ai_text": reply}
        if "backend" in cols:
            row["backend"] = "local-gen"
        if "quality" in cols:
            row["quality"] = 1
        if "created_at" in cols:
            row["created_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        keys = ",".join(row)
        marks = ",".join("?" * len(row))
        conn.execute(f"INSERT INTO training_pairs ({keys}) VALUES ({marks})", list(row.values()))
        conn.commit()
        existing.add(u.strip())
        made += 1
        if made % 25 == 0:
            rate = made / max(1e-6, time.time() - t0)
            print(f"  +{made}（累计 {have + made}），跳过 {skipped}，{rate:.2f} 条/秒", flush=True)
    total = conn.execute("SELECT COUNT(*) FROM training_pairs").fetchone()[0]
    print(f"完成：新增 {made}，跳过 {skipped}，库里共 {total} 条，用时 {time.time() - t0:.0f}s", flush=True)
    conn.close()


if __name__ == "__main__":
    sys.exit(main())
