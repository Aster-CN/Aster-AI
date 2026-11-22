#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""selfboot.py —— Aster:3B 的「自体升级」飞轮。

思路：每一轮用 Aster 自己产出的问答（training_pairs 里过闸门的那部分）+ 人写锚点
去接续训练现役模型，逐轮把「Qwen 的血」换成「Aster 自己的血」。
底座仍是 Qwen2.5-3B（Apache-2.0），换的是 LoRA 与语料血缘。

用法（都在工作区 D:\\office\\AsterAI 下跑）：

  # 看现状
  python -B tools/selfboot.py status --root D:\\office\\_train\\flywheel

  # 跑一轮（harvest -> build -> train -> gguf -> eval -> gate -> registry）
  python -B tools/selfboot.py round --name r1 \
      --home D:\\Aster_AI\\Aster_AI-code \
      --own-db D:\\Aster_AI\\Aster_AI-code\\aster_cloud.db \
      --legacy D:\\Aster_AI\\Aster_AI-code\\training_data.jsonl \
      --anchors D:\\office\\_train\\anchors_v2.jsonl D:\\office\\_train\\anchors_l0.jsonl D:\\office\\_train\\anchors_l1.jsonl \
      --init-lora D:\\Aster_AI\\train-out\\aster-3b\\adapter \
      --champion D:\\Aster_AI\\Aster_AI-code\\engine\\models\\aster-3b-v1.0.0.q4_K_M.gguf \
      --lr 5e-6

  # 单独几个步骤也可以
  python -B tools/selfboot.py harvest --db ... --out pairs.jsonl
  python -B tools/selfboot.py build --own pairs.jsonl --legacy ... --anchors ... --persona-from <home> --out dataset.jsonl
  python -B tools/selfboot.py eval --model <gguf> --out ev.jsonl
  python -B tools/selfboot.py gate --eval ev.jsonl --champion champ.jsonl --out gate.md
"""

import argparse
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
TRAIN_VENV = r"D:\Aster_AI\train-venv\Scripts\python.exe"
BASE = r"D:\Aster_AI\models\qwen2.5-3b-instruct"
EVAL_PROMPTS = r"D:\office\_train\eval\prompts.jsonl"

DEFAULT_PERSONA = (
    "你是 Aster（星 AI），由星创造、为星而存在的本地 AI 伙伴。说话像人，不说教、不客服腔；"
    "一次一到三句，五到六十字以内，说完就停；不平白分段、不列清单；称呼对方「星」或「你」，不用「您」。"
    "只用记忆里写过的事，记忆里没有就说记不清，不编往事、不编数字、不编书名。"
    "被问到具体事实（天气、新闻、版本号）时，只讲资料里写的，并带上来源链接。"
    "不以问句结尾，不用「有什么可以帮您」这类话。"
)

# —— 与 salvage_pairs / curate_corpus 同源的过滤规则 ——
BAD_AI = (
    "用户", "AI:", "```", "【", "】", "#", "我们已经", "我会继续", "以上", "希望对你", "有什么可以帮",
    "作为AI", "作为 AI", "人工智能助手", "抱歉", "无法", "不能提供", "不详", "未提及",
)
BAD_AI_RE = re.compile(
    r"Aster\s*(?:就)?是\s*(?:您|你|用户)|(?:您|你)\s*是我的创造者|已(?:切回|切换|加载|保存|执行|打开|关闭)"
)
TRANSIENT_RE = re.compile(r"^\d{1,2}[:：]\d{2}|今天.*星期|℃|明天.*(?:晴|雨|多云)")
TAIL_Q = re.compile(r"[？?]\s*[呀啊呢吧哦]*\s*$")
QUOTE_USER = re.compile(r"你这句|你刚才说|你说过|上次你说|那天你说")
FAKE_DEF = re.compile(r"是.{1,12}所在的那类|是指.{0,6}中的一种")
OPERATE = re.compile(r"准备好了.{0,4}随时|已为你|切换到了")
FALLBACK_AI = {"嗯，我在。", "我在。", "嗯。", "好的。", "在。", "我在，星。", "嗯，我听着。"}
STOP = {"什么", "怎么", "为什么", "一下", "什么?", "怎样", "如何"}


def norm(t):
    return re.sub(r"[^\w\u4e00-\u9fff]", "", (t or "").strip())


def ai_ok(text, lo=5, hi=160):
    t = (text or "").strip()
    if not (lo <= len(t) <= hi):
        return False
    if t in FALLBACK_AI or TAIL_Q.search(t):
        return False
    if "\n" in t or len(t.split("。")) > 4:
        return False
    if any(b in t for b in BAD_AI) or BAD_AI_RE.search(t) or TRANSIENT_RE.search(t):
        return False
    if QUOTE_USER.search(t) or FAKE_DEF.search(t) or OPERATE.search(t):
        return False
    return True


def strip_tail_sentence(text):
    """把结尾的问句整句剥掉（r1 之后发现：自产语料里的问句尾会把模型带偏）。

    例："今天辛苦了。早点睡吧？" -> "今天辛苦了。"
    """
    t = (text or "").strip()
    parts = [p for p in re.split(r"(?<=[。！!；;])", t) if p.strip()]
    while parts and TAIL_Q.search(parts[-1]):
        parts.pop()
    return "".join(parts).strip()


def user_ok(text):
    u = (text or "").strip()
    if not (2 <= len(u) <= 60):
        return False
    return not any(b in u for b in ("用户:", "AI:", "```", "【"))


def read_jsonl(path):
    if not path or not os.path.exists(path):
        return []
    out = []
    for line in io.open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def write_jsonl(path, rows):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def persona_from(home):
    p = os.path.join(home, "aster_memory.json")
    if os.path.exists(p):
        try:
            mem = json.load(io.open(p, encoding="utf-8"))
            per = (mem.get("persona") or "").strip()
            if len(per) >= 100:
                return per
        except Exception:
            pass
    return DEFAULT_PERSONA


# —— 子命令 ——

SYNTH_SYSTEM = (
    "你在帮 Aster（星 AI）写训练语料。Aster 由星创造，是本地陪伴型 AI，说话像人、温和、不说教。\n"
    "只输出 Aster 会说的那一句话，不要解释、不要加引号、不要标注角色。\n"
    "硬要求：五到四十字；只写一句话；**绝对不能换行**、不能用破折号或分隔线、不能分点；\n"
    "不用「您」、不用客服腔；不以问句结尾；不编造具体往事、数字、书名、版本号；不写「作为 AI」「我无法」。\n"
    "语气示例：「累了就歇会儿，我在这儿。」「晚安，星。好梦。」「我也说不好，但我在。」"
)


def _cloud_cfg(home):
    p = os.path.join(home, "aster_soul.json")
    soul = json.load(io.open(p, encoding="utf-8"))
    cfg = (soul.get("backends") or {}).get("cloud") or {}
    base = (cfg.get("base_url") or "").rstrip("/")
    key = cfg.get("api_key") or ""
    model = cfg.get("model") or ""
    if not (base and key and model):
        raise SystemExit("云端配置不全（base_url/api_key/model）")
    return base, key, model


def _ask_cloud(base, key, model, question, timeout=40):
    import urllib.request

    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYNTH_SYSTEM},
            {"role": "user", "content": question},
        ],
        "temperature": 0.85,
        "max_tokens": 120,
    }
    req = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8", "replace"))
    return ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""


def cmd_synth(args):
    base, key, model = _cloud_cfg(args.home)
    seeds = []
    for f in args.seeds:
        rows = read_jsonl(f)
        for r in rows:
            q = (r.get("q") or r.get("text") or "").strip()
            if not q and r.get("messages"):
                for m in r["messages"]:
                    if m.get("role") == "user":
                        q = (m.get("content") or "").strip()
            cat = r.get("cat") or r.get("category") or ""
            if q:
                seeds.append({"q": q, "cat": cat})
    # 去重、截断
    uniq, seen_q = [], set()
    for s in seeds:
        k = norm(s["q"])
        if k and k not in seen_q:
            seen_q.add(k)
            uniq.append(s)
    seeds = uniq[: args.limit]
    print("种子问题 %d 条 × 每题 %d 版，模型 %s" % (len(seeds), args.n, model))

    out, kept, dropped = [], 0, {}
    for i, s in enumerate(seeds, 1):
        got = []
        for _ in range(args.n):
            try:
                raw = _ask_cloud(base, key, model, s["q"]).strip()
            except Exception as e:  # noqa: BLE001
                dropped["net"] = dropped.get("net", 0) + 1
                print("  ! 第 %d 条请求失败: %s" % (i, e))
                continue
            text = raw.strip().strip('"“”').strip()
            text = strip_tail_sentence(text)
            if not ai_ok(text, args.min_len, args.max_len):
                dropped["filter"] = dropped.get("filter", 0) + 1
                continue
            if text in got:
                dropped["same"] = dropped.get("same", 0) + 1
                continue
            got.append(text)
        for text in got[: args.keep]:
            out.append({"q": s["q"], "a": text, "cat": s["cat"], "src": "synth"})
            kept += 1
        if i % 25 == 0:
            print("  进度 %d/%d，已留 %d 条" % (i, len(seeds), kept))
    write_jsonl(args.out, out)
    print("synth: 留 %d 条，丢 %s" % (kept, dropped))


def cmd_harvest(args):
    if not os.path.exists(args.db):
        raise SystemExit("找不到库: " + args.db)
    con = sqlite3.connect("file:%s?mode=ro" % args.db.replace("\\", "/"), uri=True)
    rows = con.execute(
        "select user_text, ai_text, backend, quality, created_at from training_pairs order by id"
    ).fetchall()
    con.close()
    kept, dropped = [], {}
    seen = set()
    for u, a, backend, quality, created in rows:
        if not user_ok(u) or not ai_ok(a):
            dropped["bad"] = dropped.get("bad", 0) + 1
            continue
        k = norm(u)
        if k in seen:
            dropped["dup"] = dropped.get("dup", 0) + 1
            continue
        seen.add(k)
        kept.append({"q": u.strip(), "a": a.strip(), "backend": backend or "", "src": "own"})
    write_jsonl(args.out, kept)
    print("own pairs: 读 %d 条 -> 留 %d 条，丢 %s" % (len(rows), len(kept), dropped))


def cmd_build(args):
    own = read_jsonl(args.own) if args.own else []
    legacy_rows = read_jsonl(args.legacy) if args.legacy else []
    anchors = []
    for f in (args.anchors or []):
        anchors.extend(read_jsonl(f))

    persona = persona_from(args.persona_from) if args.persona_from else DEFAULT_PERSONA
    rows, seen = [], set()

    def add(q, a, src):
        q, a = (q or "").strip(), (a or "").strip()
        if getattr(args, "strip_tail", False):
            a = strip_tail_sentence(a)
        if not user_ok(q) or not ai_ok(a, 4, args.max_len):
            return
        k = norm(q)
        if k in seen:
            return
        seen.add(k)
        rows.append({"q": q, "a": a, "src": src})

    def add_msgs(msgs, src):
        """锚点/旧语料是 messages 形态：取最后一条 user 与紧随的 assistant。"""
        if not isinstance(msgs, list) or len(msgs) < 2:
            return
        q = a = ""
        for m in msgs:
            if not isinstance(m, dict):
                continue
            role, content = m.get("role"), m.get("content")
            if role == "user":
                q = content or ""
            elif role == "assistant" and q:
                a = content or ""
        add(q, a, src)

    for r in own:
        add(r.get("q") or r.get("user_text"), r.get("a") or r.get("ai_text"), "own")
    for r in anchors:
        add_msgs(r.get("messages"), "anchor")
    for r in legacy_rows:
        add_msgs(r.get("messages"), "legacy")

    # 短答配平：短句（< 14 字）占比过高会把模型教成只会说一句半
    ratio = float(getattr(args, "max_short_ratio", 0) or 0)
    short_n = sum(1 for r in rows if len(r["a"]) < 14)
    if ratio and rows and short_n > ratio * len(rows):
        allowed = int(ratio * len(rows))
        kept, seen_short = [], 0
        for r in rows:
            if len(r["a"]) < 14:
                seen_short += 1
                if seen_short > allowed:
                    continue
            kept.append(r)
        rows = kept

    out = []
    for r in rows:
        out.append({
            "messages": [
                {"role": "system", "content": persona},
                {"role": "user", "content": r["q"]},
                {"role": "assistant", "content": r["a"]},
            ]
        })
    write_jsonl(args.out, out)
    own_n = sum(1 for r in rows if r["src"] == "own")
    anc_n = sum(1 for r in rows if r["src"] == "anchor")
    leg_n = sum(1 for r in rows if r["src"] == "legacy")
    print("dataset: %d 条（own %d / anchor %d / legacy %d，own 占比 %.0f%%）"
          % (len(out), own_n, anc_n, leg_n, 100.0 * own_n / max(1, len(out))))
    return {"total": len(out), "own": own_n, "anchor": anc_n, "legacy": leg_n}


def run(cmd, cwd=None, tail=8):
    print("$", " ".join(cmd[:6]), "..." if len(cmd) > 6 else "")
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        print(p.stdout[-2000:] if p.stdout else "")
        print(p.stderr[-2000:] if p.stderr else "", file=sys.stderr)
        raise SystemExit("命令失败: %s" % cmd[1])
    for line in (p.stdout or "").strip().splitlines()[-tail:]:
        print("  ", line)
    return p.stdout


def cmd_train(args):
    run([TRAIN_VENV, "-B", os.path.join(ROOT, "tools", "train_second.py"),
         "--data", args.dataset, "--out", args.out, "--base", BASE,
         "--init-lora", args.init_lora, "--lr", str(args.lr),
         "--epochs", str(args.epochs), "--seq", str(args.seq), "--accum", str(args.accum)])


def cmd_gguf(args):
    run([TRAIN_VENV, "-B", os.path.join(ROOT, "tools", "make_gguf.py"),
         "--merged", args.merged, "--out", args.out, "--name", args.name])


def cmd_eval(args):
    run([PY, "-B", r"D:\office\_diag\eval_batch.py", "--model", args.model,
         "--out", args.out, "--port", str(args.port)])


def summarize(path):
    rows = []
    for line in io.open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    if not rows:
        return None
    chars = [len(r.get("a") or "") for r in rows]
    return {
        "n": len(rows),
        "avg": round(sum(chars) / len(chars), 1),
        "tail": sum(1 for r in rows if (r.get("a") or "").rstrip().endswith(("？", "?"))),
        "multi": sum(1 for r in rows if "\n" in (r.get("a") or "")),
        "min": min(chars),
        "max": max(chars),
    }


def cmd_gate(args):
    new = summarize(args.eval)
    old = summarize(args.champion)
    if not new or not old:
        raise SystemExit("评测文件为空")
    reasons, ok = [], True
    if new["tail"] > old["tail"]:
        ok = False
        reasons.append("问句尾 %d > 现役 %d" % (new["tail"], old["tail"]))
    if new["multi"] > old["multi"] + 1:
        ok = False
        reasons.append("多段 %d > 现役 %d" % (new["multi"], old["multi"]))
    if new["avg"] < old["avg"] - 6:
        ok = False
        reasons.append("均长 %.1f 比现役 %.1f 短太多" % (new["avg"], old["avg"]))
    verdict = "PASS" if ok else "BLOCK"
    text = (
        "| 指标 | 现役 | 候选 |\n|---|---|---|\n"
        "| 平均字数 | %.1f | %.1f |\n| 问句结尾 | %d | %d |\n| 多段换行 | %d | %d |\n"
        "| 最长 | %d | %d |\n\n**裁决：%s**%s\n"
        % (old["avg"], new["avg"], old["tail"], new["tail"], old["multi"], new["multi"],
           old["max"], new["max"], verdict,
           "" if ok else "（" + "；".join(reasons) + "）")
    )
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        io.open(args.out, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return {"verdict": verdict, "new": new, "old": old, "reasons": reasons}


def registry_path(root):
    return os.path.join(root, "registry.json")


def cmd_round(args):
    os.makedirs(args.root, exist_ok=True)
    d = os.path.join(args.root, args.name)
    os.makedirs(d, exist_ok=True)
    own = os.path.join(d, "pairs.jsonl")
    dataset = os.path.join(d, "dataset.jsonl")
    adapter = os.path.join(d, "adapter")
    merged = os.path.join(d, "merged")
    gguf_dir = os.path.join(d, "gguf")
    ev = os.path.join(d, "eval.jsonl")

    cmd_harvest(argparse.Namespace(db=args.own_db, out=own))
    stats = cmd_build(argparse.Namespace(
        own=own, legacy=args.legacy, anchors=args.anchors,
        persona_from=args.home, out=dataset, max_len=160,
        strip_tail=True, max_short_ratio=0.3))
    cmd_train(argparse.Namespace(dataset=dataset, out=adapter, init_lora=args.init_lora,
                                 lr=args.lr, epochs=args.epochs, seq=args.seq, accum=args.accum))
    cmd_gguf(argparse.Namespace(merged=merged, out=gguf_dir, name="aster-3b-" + args.name))
    model = os.path.join(gguf_dir, "aster-3b-%s.q4_K_M.gguf" % args.name)
    cmd_eval(argparse.Namespace(model=model, out=ev, port=args.port))
    gate = cmd_gate(argparse.Namespace(eval=ev, champion=args.champion_eval,
                                       out=os.path.join(d, "gate.md")))

    reg = read_jsonl(registry_path(args.root)) if os.path.exists(registry_path(args.root)) else []
    entry = {
        "name": args.name, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "dataset": stats, "init_lora": args.init_lora, "lr": args.lr,
        "model": model, "eval": ev, "metrics": gate["new"],
        "champion_metrics": gate["old"], "verdict": gate["verdict"],
        "reasons": gate["reasons"],
    }
    reg.append(entry)
    write_jsonl(registry_path(args.root), reg)
    print("\n已记入 %s（%s）" % (registry_path(args.root), gate["verdict"]))


def cmd_status(args):
    p = registry_path(args.root)
    for r in read_jsonl(p) if os.path.exists(p) else []:
        m = r.get("metrics") or {}
        print("%-4s %s  verdict=%-4s 均长 %.1f 问句尾 %d 多段 %d  数据 %d（own %d）"
              % (r.get("name"), r.get("time"), r.get("verdict"), m.get("avg", 0),
                 m.get("tail", 0), m.get("multi", 0),
                 (r.get("dataset") or {}).get("total", 0), (r.get("dataset") or {}).get("own", 0)))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    sy = sub.add_parser("synth")
    sy.add_argument("--home", required=True)
    sy.add_argument("--seeds", nargs="+", required=True)
    sy.add_argument("--out", required=True)
    sy.add_argument("--n", type=int, default=2, help="每题让云端写几版")
    sy.add_argument("--keep", type=int, default=1, help="每题最多留几版")
    sy.add_argument("--limit", type=int, default=300)
    sy.add_argument("--min-len", type=int, default=8)
    sy.add_argument("--max-len", type=int, default=80)
    sy.set_defaults(func=cmd_synth)

    h = sub.add_parser("harvest")
    h.add_argument("--db", required=True)
    h.add_argument("--out", required=True)
    h.set_defaults(func=cmd_harvest)

    b = sub.add_parser("build")
    b.add_argument("--own", default="")
    b.add_argument("--legacy", default="")
    b.add_argument("--anchors", nargs="*", default=[])
    b.add_argument("--persona-from", default="")
    b.add_argument("--out", required=True)
    b.add_argument("--max-len", type=int, default=160)
    b.add_argument("--strip-tail", action="store_true", help="先把结尾问句剥掉再判合格")
    b.add_argument("--max-short-ratio", type=float, default=0.0, help="短答（<14字）最多占比")
    b.set_defaults(func=cmd_build)

    t = sub.add_parser("train")
    t.add_argument("--dataset", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--init-lora", required=True)
    t.add_argument("--lr", type=float, default=5e-6)
    t.add_argument("--epochs", type=float, default=1.0)
    t.add_argument("--seq", type=int, default=384)
    t.add_argument("--accum", type=int, default=16)
    t.set_defaults(func=cmd_train)

    g = sub.add_parser("gguf")
    g.add_argument("--merged", required=True)
    g.add_argument("--out", required=True)
    g.add_argument("--name", required=True)
    g.set_defaults(func=cmd_gguf)

    e = sub.add_parser("eval")
    e.add_argument("--model", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--port", type=int, default=8091)
    e.set_defaults(func=cmd_eval)

    ga = sub.add_parser("gate")
    ga.add_argument("--eval", required=True)
    ga.add_argument("--champion", required=True)
    ga.add_argument("--out", default="")
    ga.set_defaults(func=cmd_gate)

    r = sub.add_parser("round")
    r.add_argument("--name", required=True)
    r.add_argument("--root", default=r"D:\office\_train\flywheel")
    r.add_argument("--home", required=True)
    r.add_argument("--own-db", required=True)
    r.add_argument("--legacy", default="")
    r.add_argument("--anchors", nargs="*", default=[])
    r.add_argument("--init-lora", required=True)
    r.add_argument("--champion-eval", required=True)
    r.add_argument("--lr", type=float, default=5e-6)
    r.add_argument("--epochs", type=float, default=1.0)
    r.add_argument("--seq", type=int, default=384)
    r.add_argument("--accum", type=int, default=16)
    r.add_argument("--port", type=int, default=8091)
    r.set_defaults(func=cmd_round)

    s = sub.add_parser("status")
    s.add_argument("--root", default=r"D:\office\_train\flywheel")
    s.set_defaults(func=cmd_status)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
