#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""121-BM 嵌合报告（只读）。

看一眼「骨架 + 大脑 + mod」四件东西是否真的接在一起：
    python -B tools/bm_report.py            # 快速：文件大小与配置
    python -B tools/bm_report.py --deep     # 再算一次模型 SHA256（慢，2 GB 约 5 秒）
    python -B tools/bm_report.py --home D:\Aster_AI\Aster_AI-code
"""

import argparse
import hashlib
import json
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)


def _fmt(n):
    n = int(n or 0)
    if n >= 1 << 30:
        return "%.2f GB" % (n / float(1 << 30))
    if n >= 1 << 20:
        return "%.1f MB" % (n / float(1 << 20))
    return "%d B" % n


def _sha16(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def main():
    try:  # Windows 控制台默认 GBK，报告里有 ✅/❌，不改就会 UnicodeEncodeError
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="121-BM 嵌合报告（只读）")
    ap.add_argument("--home", default=os.environ.get("ASTER_HOME") or REPO,
                    help="数据目录（默认 ASTER_HOME 或仓库根）")
    ap.add_argument("--engine", default=os.environ.get("ASTER_ENGINE_DIR"),
                    help="引擎目录（默认 ASTER_ENGINE_DIR 或 <home>\\engine）")
    ap.add_argument("--deep", action="store_true", help="计算模型 SHA256 前 16 位")
    args = ap.parse_args()

    os.environ["ASTER_HOME"] = os.path.abspath(args.home)
    if args.engine:
        os.environ["ASTER_ENGINE_DIR"] = os.path.abspath(args.engine)
    import agent_gui as core  # noqa: E402  （必须在设好环境变量之后导入）

    # 让报告看到「应用真正会加载的那个大脑」：soul 里的 engine_dir / model_path
    try:
        core.apply_brain_paths(core.load_json(core.SOUL_JSON, {}) or {})
    except Exception as e:
        print("（跳过 soul 大脑路径：%s）" % e)

    st = core.brain_status()
    out = []
    out.append("121-BM 嵌合报告")
    out.append("=" * 52)

    # ---- 骨架 ----
    body = os.path.join(core.APP_DIR, "agent_gui.py")
    out.append("[骨架 121]")
    out.append("  Python 主体 : %s（%d 行）" % (body, _count_lines(body)))
    soul = _load_json(core.SOUL_JSON)
    mem = _load_json(core.MEMORY_JSON)
    if soul is None:
        out.append("  灵魂 JSON   : ❌ 缺失或解析失败 %s" % core.SOUL_JSON)
    else:
        persona = (soul.get("persona") or (mem or {}).get("persona") or "")
        where = "soul" if soul.get("persona") else ("memory" if persona else "?")
        out.append("  灵魂 JSON   : %s（%.1f KB，persona %d 字[%s]，后端=%s）"
                   % (_fmt(os.path.getsize(core.SOUL_JSON)), os.path.getsize(core.SOUL_JSON) / 1024.0,
                      len(persona), where, soul.get("active_backend")))
    if mem is None:
        out.append("  本地记忆    : ❌ 缺失或解析失败 %s" % core.MEMORY_JSON)
    else:
        out.append("  本地记忆    : %s（对话 %d 条，知识 %d 条）"
                   % (_fmt(os.path.getsize(core.MEMORY_JSON)),
                      len(mem.get("recent_dialogs") or []), len(mem.get("knowledge_db") or [])))
    out.append("  SQL 记忆    : " + _db_line(core.CLOUD_DB))

    # ---- 大脑 B ----
    out.append("[大脑 B]")
    out.append("  档位        : %s（%s）ctx=%d ngl=%d b=%d ub=%d t=%d"
               % (core.PROFILE, core.PROFILE_REASON, core.EMBED_CTX, core.EMBED_NGL,
                  core.EMBED_BATCH, core.EMBED_UBATCH, core.EMBED_THREADS))
    if not st["ok"]:
        for p in st["problems"]:
            out.append("  ❌ " + p)
    else:
        fp = core.brain_fingerprint(st["model"], deep=args.deep)
        out.append("  引擎        : %s" % st["server"])
        out.append("  模型        : %s（%s%s）" % (fp.get("model"), _fmt(fp.get("size")),
                                                 "，sha256_16=" + fp["sha256_16"] if args.deep else ""))
        out.append("  引擎目录    : %s" % st["engine_dir"])
    bound = (soul or {}).get("brain") or {}
    if bound:
        same = (not st["ok"]) or bound.get("size") == os.path.getsize(st["model"])
        out.append("  绑定记录    : %s，%d MB%s" % (bound.get("model") or "?", int((bound.get("size") or 0) / 1048576),
                                                  "" if same else "（与当前模型不一致，换过脑）"))
    else:
        out.append("  绑定记录    : 无（还没启动过，或旧灵魂）")

    # ---- mod 层 M ----
    out.append("[mod 层 M]")
    cfg = (soul or {}).get("mods") or {}
    enabled = cfg.get("enabled") or []
    out.append("  启用        : %s" % (", ".join(enabled) if enabled else "无"))
    missing, legacy = [], []
    for mid in enabled:
        if os.path.isdir(os.path.join(core.MODS_DIR, mid)):
            continue
        if os.path.isfile(os.path.join(core.MODS_DIR, mid + ".py")):
            legacy.append(mid)      # 旧接口单文件插件（mods/xxx.py）也算在
            continue
        missing.append(mid)
    if legacy:
        out.append("  旧接口      : " + ", ".join(legacy) + "（mods/*.py）")
    if missing:
        out.append("  ❌ 目录缺失  : " + ", ".join(missing))
    else:
        out.append("  目录        : 均在 %s" % core.MODS_DIR)

    out.append("-" * 52)
    ok = st["ok"] and soul is not None and mem is not None and not missing
    out.append("结论：%s" % ("✅ 121-BM 完整（骨架 + 大脑 + mod 均已嵌合）" if ok
                             else "❌ 不完整：缺 " + ("；".join(
                                 ([] if st["ok"] else st["problems"])
                                 + ([] if soul is not None else ["灵魂 JSON"])
                                 + ([] if mem is not None else ["本地记忆 JSON"])
                                 + ([] if not missing else ["mod 目录 " + ",".join(missing)])))))
    print("\n".join(out))
    return 0 if ok else 1


def _count_lines(path):
    try:
        with open(path, "rb") as f:
            return sum(1 for _ in f)
    except Exception:
        return 0


def _load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _db_line(path):
    if not os.path.exists(path):
        return "❌ 缺失 " + path
    try:
        conn = sqlite3.connect("file:%s?mode=ro" % path.replace("\\", "/"), uri=True, timeout=5)
        cur = conn.cursor()
        facts = cur.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        pairs = cur.execute("SELECT COUNT(*) FROM training_pairs").fetchone()[0]
        integrity = cur.execute("PRAGMA integrity_check").fetchone()[0]
        conn.close()
        return "%s（facts %d，pairs %d，integrity=%s）" % (_fmt(os.path.getsize(path)), facts, pairs, integrity)
    except Exception as e:
        return "❌ 打不开：%s" % e


if __name__ == "__main__":
    sys.exit(main())
