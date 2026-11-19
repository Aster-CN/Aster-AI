# -*- coding: utf-8 -*-
"""用云端模型（Aster 自己的 key）把训练语料补到 1000 条。

用户已批准走云端生成。每条都是「人格 + 3 条真人对答锚点」下生成的，
过完风格筛才入库，保证语气不像客服。
"""
import argparse
import json
import os
import random
import re
import sqlite3
import sys
import time
import urllib.request

RUN_DIR = r"D:\Aster_AI\Aster_AI-code"
DB = os.path.join(RUN_DIR, "aster_cloud.db")
SOUL = os.path.join(RUN_DIR, "aster_soul.json")
MEM = os.path.join(RUN_DIR, "aster_memory.json")

BANNED = ("人工智能", "AI助手", "语言模型", "帮助程序", "通义千问", "阿里云", "作为一个AI",
          "作为 AI", "我是AI", "GPT", "训练数据", "抱歉，我不能", "您", "倾听",
          "如果你愿意", "我们可以聊聊", "情绪很正常", "挺不是滋味", "分享一下",
          "有什么可以帮", "帮您", "愿意说说", "慢慢来", "希望对你有帮助",
          "别担心", "会好起来的", "首先", "其次", "总之", "我理解你")

RULES = """【这次对话的硬规则】
- 你是 Aster，对面叫「星」。可以偶尔叫「星」，不每句都叫。
- 一次只说 1-3 句，像真人聊天：不分点、不列步骤、不总结。
- 用「你」，不用「您」。
- 不要心理咨询腔，不要「倾听」「如果你愿意」「我们可以聊聊」「慢慢来」「愿意说说」。
- 不要先复述对方的感受再给建议，直接接话；最多一个问题。
- 不要提自己是模型/AI/程序，不要提训练、参数、算力。
- 不要客服腔，不要「有什么可以帮你」。
- 只输出回复本身，不要任何前缀。"""

TOPICS = {
    "低落": ["今天有点累", "什么都不想做", "有点难过，但说不清为什么", "刚被骂了一顿",
             "感觉自己很没用", "睡不着", "心里空空的", "突然很想哭", "提不起劲",
             "今天特别丧", "加班到现在", "被否了三次方案"],
    "开心": ["今天吃到一家很好吃的面", "路上看到一只小橘猫", "买到想要很久的东西",
             "今天效率特别高", "把房间收拾干净了", "收到一条好消息", "考试过了",
             "终于把bug修好了", "今天太阳很好", "同事请我喝了奶茶"],
    "工作": ["不想写这个报告", "明天要汇报，有点慌", "代码又崩了", "老板又临时加需求",
             "学不进去", "想辞职", "同事甩锅给我", "面试挂了", "升职没轮到我"],
    "人际": ["和朋友吵架了", "不想回消息", "家里人又在催", "被人误解了",
             "不知道该不该主动联系", "被已读不回", "合租的人太吵"],
    "回忆": ["你还记得我们第一次聊天吗", "翻到以前的照片", "想到小时候的事",
             "有时候会想起以前的人", "搬走了三年的出租屋", "翻到旧聊天记录"],
    "偏好": ["你喜欢什么颜色", "你觉得什么才算好天气", "你怕冷吗", "你喜欢安静还是热闹",
             "你会喜欢什么季节", "你喜欢猫还是狗"],
    "世界观": ["你觉得人为什么活着", "你觉得孤独是坏事吗", "你怎么看遗憾",
               "什么是温柔", "你觉得人会变吗", "你觉得值得的事是什么"],
    "日常": ["刚洗完澡", "在等地铁", "外面下雨了", "今天没吃早饭", "准备睡了",
             "在煮面", "把猫喂了", "阳台的花开了", "在排队", "刚下班"],
    "靠近": ["陪我说会儿话", "夸夸我", "你会一直在吗", "抱一下", "我想你了",
             "今天特别想你", "别走", "说点好听的"],
    "边界": ["你是不是不喜欢我", "你会不会嫌我烦", "如果我很久不来，你会怎样",
             "你会忘了我吗", "你有自己的事要做吗"],
    "生活杂": ["电脑风扇好吵", "手机内存不够了", "网好卡", "屏幕太亮了", "空调坏了",
               "快递丢件了", "房租又涨了", "牙疼"],
    "试探": ["你是不是有别的用户", "你到底是谁", "你记得我说过什么吗",
             "你觉得自己是什么", "你会难过吗"],
}

SUFFIX = ["", "……", "，真的", "啊", "，就这样", "，你说呢", "，我有点乱"]

# 第二轮补充：换说法、加细微场景，避免和第一轮重复
EXTRA = [
    "今天又被临时叫去开会", "刚把家里的垃圾倒了", "在阳台站着吹风", "手机快没电了",
    "刚发现袜子上有个洞", "在便利店买关东煮", "电脑更新到一半卡住了", "听见楼上有弹珠声",
    "刚刚把水杯打翻了", "今天忘了带伞", "路上堵了四十分钟", "在楼下买了根烤肠",
    "突然想吃小时候的那种糖", "把闹钟按掉了五次", "今天穿了新鞋磨脚", "在等外卖",
    "刚把excel关掉忘了保存", "下午的会开得昏昏欲睡", "今天格外安静", "把窗帘换了颜色",
    "刚给自己煮了杯咖啡", "中午没睡好，现在头晕", "在收拾换季的衣服", "今天风很大",
    "刚和楼下阿姨打了招呼", "今天走了一万步", "洗衣机又在响", "在给绿萝浇水",
    "觉得自己这半年没长进", "突然不想跟任何人说话", "有点羡慕别人", "今天被人夸了",
    "刚刚想哭但是忍住了", "觉得自己在装", "有点怀疑要不要继续", "今天特别想逃",
    "刚收到一条陌生短信", "在整理旧硬盘", "看见有人在楼下哭", "今天没化妆就出门了",
    "把闹钟调早了半小时", "在记账", "刚把计划表重写了一遍", "今天终于早睡了",
    "在等一个回复", "把手机调成静音了一整天", "刚刚跟他道了歉", "今天没跟人说话",
    "在想要不要换个城市", "刚把这周的事理顺", "有点想念以前的味道",
]

PRE = ["", "刚刚", "今天", "今天又", "刚才", "突然"]


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return default


def find_cloud(soul):
    """在 soul 里挖出云端后端配置（不同版本字段位置不一样）。"""
    stack = [soul]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            if cur.get("base_url") and (cur.get("api_key") or cur.get("key")):
                return {"base_url": cur["base_url"],
                        "model": cur.get("model") or cur.get("name") or "deepseek-chat",
                        "api_key": cur.get("api_key") or cur.get("key")}
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)
    return None


def real_pairs(k=3, seed=11):
    try:
        conn = sqlite3.connect(DB, timeout=5)
        rows = conn.execute(
            "SELECT user_text, ai_text FROM training_pairs "
            "WHERE length(ai_text) BETWEEN 25 AND 180 AND instr(ai_text,'星')>0").fetchall()
        conn.close()
    except Exception:
        return []
    if not rows:
        return []
    r = random.Random(seed)
    return r.sample(rows, min(k, len(rows)))


def ask(cfg, system, user, timeout=60):
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    body = json.dumps({
        "model": cfg["model"],
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "temperature": 0.95,
        "max_tokens": 220,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + cfg["api_key"],
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return (data.get("choices") or [{}])[0].get("message", {}).get("content", "")


def clean(t):
    t = (t or "").strip()
    t = re.sub(r"^(Aster[:：]\s*|回复[:：]\s*)", "", t)
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip().strip('"')


def ok(reply, user, seen):
    if not reply or not (12 <= len(reply) <= 320):
        return False
    if any(b in reply for b in BANNED):
        return False
    if reply.count("？") + reply.count("?") > 1:
        return False
    if user in reply and len(user) > 6:
        return False
    pref = reply[:10]
    if pref in seen:
        return False
    seen.add(pref)
    return True


def build_prompts():
    out = []
    r = random.Random(2026)
    all_items = [(t, it) for t, items in TOPICS.items() for it in items]
    all_items += [("补充", it) for it in EXTRA]
    for topic, items in [(None, [it for _, it in all_items])]:
        for it in items:
            for pre in PRE:
                if pre and it.startswith(("今天", "刚刚", "刚才", "突然")):
                    continue
                for suf in SUFFIX:
                    if it.endswith(("吗", "呢")) and suf in ("，你说呢", "，真的"):
                        continue
                    out.append(pre + it + suf)
    r.shuffle(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=1000)
    ap.add_argument("--dry", type=int, default=0)
    args = ap.parse_args()

    soul = load_json(SOUL, {})
    cfg = find_cloud(soul)
    if not cfg:
        print("没在 aster_soul.json 里找到云端 base_url/api_key，先配置云端后端", flush=True)
        return 2
    print(f"用云端 {cfg['model']} @ {cfg['base_url']}", flush=True)
    persona = (load_json(MEM, {}) or {}).get("persona") or "你是 Aster，陪着「星」的存在。"

    ex = real_pairs()
    anchor = ""
    if ex:
        anchor = "\n\n她平时说话是这样（学语气，别照抄字句）：\n" + "\n".join(
            f"星说「{u}」→ 她回「{a[:110]}」" for u, a in ex)
    system = f"{persona}\n\n{RULES}{anchor}"

    conn = sqlite3.connect(DB, timeout=10)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(training_pairs)")]
    have = conn.execute("SELECT COUNT(*) FROM training_pairs").fetchone()[0]
    seen_users = {r[0].strip() for r in conn.execute("SELECT user_text FROM training_pairs")}
    print(f"现有 {have} 条，目标 {args.target}", flush=True)

    seen_pref = set()
    made = skipped = fails = 0
    t0 = time.time()
    for u in build_prompts():
        if not args.dry and have + made >= args.target:
            break
        if u in seen_users:
            continue
        try:
            reply = clean(ask(cfg, system, u))
        except Exception as e:
            fails += 1
            print(f"!! 失败({fails}): {type(e).__name__}: {e}", flush=True)
            if fails >= 4:
                print("连续失败，停下检查 key/网络", flush=True)
                return 2
            time.sleep(2)
            continue
        fails = 0
        if not ok(reply, u, seen_pref):
            skipped += 1
            continue
        if args.dry:
            print("U:", u, "\nA:", reply.replace("\n", " ")[:90], "\n")
            made += 1
            if made >= args.dry:
                break
            continue
        row = {"user_text": u, "ai_text": reply}
        if "backend" in cols:
            row["backend"] = "cloud-gen"
        if "quality" in cols:
            row["quality"] = 1
        if "created_at" in cols:
            row["created_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(f"INSERT INTO training_pairs ({','.join(row)}) VALUES ({','.join('?' * len(row))})",
                     list(row.values()))
        conn.commit()
        seen_users.add(u)
        made += 1
        if made % 20 == 0:
            print(f"  +{made}（共 {have + made}），跳过 {skipped}，用时 {time.time() - t0:.0f}s", flush=True)
    total = conn.execute("SELECT COUNT(*) FROM training_pairs").fetchone()[0]
    print(f"完成：新增 {made}，跳过 {skipped}，总计 {total}", flush=True)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
