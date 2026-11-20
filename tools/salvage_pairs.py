"""从 aster_cloud.db 的 training_pairs 里打捞可用于 L0 蒸馏的干净对话。

规则（保守，只做删减不做改写，唯一例外是去掉结尾的问句）：
- 用户侧：2~60 字，非纯符号
- AI 侧：去掉结尾问句后剩 >= 8 字；8~120 字；<= 3 句；无 markdown/列表/代码/元词
- 不含反向身份、事件式事实、兜底句、测试残留
- 归一化去重（同一句 AI 最多留 2 例）

输出：jsonl，每行 {"messages":[{system},{user},{assistant}], "src": "pairs#<id>"}
"""
import argparse
import json
import re
import sqlite3

DEFAULT_SRC = r"D:\Aster_AI\Aster_AI-code\aster_cloud.db"
DEFAULT_PERSONA = r"D:\Aster_AI\Aster_AI-code\aster_memory.json"

BAD_AI = [
    "用户:", "AI:", "【", "】", "```", "1.", "2.", "3.", "- ", "* ",
    "用户询问", "用户提到", "用户说", "用户觉得", "测试", "验证", "调试",
    "日志", "参数", "接口", "我目前没有", "无法获取", "没有接入", "不能联网",
    "没有实时", "抱歉", "作为一个", "根据你提供的",
    # 机器腔 / 技术客服腔
    "待命", "指令", "运行平稳", "一切正常", "系统", "架构", "框架", "功能",
    "版本", "模块", "配置", "模型", "参数", "部署", "集成", "算法",
    # 称呼与身份错位
    "您",
]
BAD_AI_RE = re.compile(r"Aster\s*(?:就)?是\s*(?:您|你|用户)|(?:您|你)\s*是我的创造者|已(?:切回|切换|加载|保存|执行|打开|关闭)")
TRANSIENT_RE = re.compile(r"^\d{1,2}[:：]\d{2}|今天.*星期|℃|明天.*(?:晴|雨|多云)")
BAD_USER = ["用户:", "AI:", "```", "【"]
FALLBACK_AI = {"嗯，我在。", "我在。", "嗯。", "好的。", "在。", "我在，星。"}

SENT_SPLIT = re.compile(r"(?<=[。！？；!?;])")


def strip_tail_question(text):
    """去掉结尾的问句（只删问句，不改其它句子）。"""
    parts = [p for p in SENT_SPLIT.split(text) if p.strip()]
    while parts and parts[-1].strip().endswith(("？", "?")):
        parts.pop()
    return "".join(parts).strip()


def bad(text, bads):
    return any(b in text for b in bads)


def norm(text):
    return re.sub(r"[^\w\u4e00-\u9fff]", "", text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DEFAULT_SRC)
    ap.add_argument("--persona", default=DEFAULT_PERSONA)
    ap.add_argument("--out", default=r"D:\office\_train\dataset_salvaged.jsonl")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()

    persona = json.load(open(args.persona, encoding="utf-8"))["persona"]
    con = sqlite3.connect("file:" + args.db.replace("\\", "/") + "?mode=ro", uri=True)
    rows = con.execute(
        "select id,user_text,ai_text,backend from training_pairs order by id"
    ).fetchall()

    kept, dropped = [], {"user-too-short": 0, "bad-ai": 0, "bad-user": 0,
                         "fallback": 0, "ai-too-short": 0, "ai-too-long": 0,
                         "too-many-sentences": 0, "duplicate": 0}
    seen_ai = {}
    for pid, user, ai, backend in rows:
        user = (user or "").strip()
        ai = (ai or "").strip()
        if len(user) < 2 or len(norm(user)) < 1 or user.startswith("/"):
            dropped["user-too-short"] += 1
            continue
        if bad(user, BAD_USER):
            dropped["bad-user"] += 1
            continue
        if ai in FALLBACK_AI:
            dropped["fallback"] += 1
            continue
        if bad(ai, BAD_AI) or BAD_AI_RE.search(ai) or TRANSIENT_RE.search(ai):
            dropped["bad-ai"] += 1
            continue
        ai = strip_tail_question(ai)
        if len(ai) < 8:
            dropped["ai-too-short"] += 1
            continue
        if len(ai) > 120:
            dropped["ai-too-long"] += 1
            continue
        if len([p for p in SENT_SPLIT.split(ai) if p.strip()]) > 3:
            dropped["too-many-sentences"] += 1
            continue
        key = norm(ai)
        if seen_ai.get(key, 0) >= 2:
            dropped["duplicate"] += 1
            continue
        seen_ai[key] = seen_ai.get(key, 0) + 1
        kept.append({
            "messages": [
                {"role": "system", "content": persona},
                {"role": "user", "content": user},
                {"role": "assistant", "content": ai},
            ],
            "src": f"pairs#{pid}",
        })

    print(f"原始 {len(rows)} 条 → 可救回 {len(kept)} 条")
    for k, v in dropped.items():
        if v:
            print(f"  丢弃 {k}: {v}")
    if args.dry:
        for item in kept[:5]:
            print("-", item["messages"][1]["content"], "=>", item["messages"][2]["content"])
        return
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        for item in kept:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    print("输出:", args.out)


if __name__ == "__main__":
    main()
