# -*- coding: utf-8 -*-
r"""运行区完整性自检 —— 骨架（121）/ 模型（B）/ 本体（可执行体）三段，任一段不合格退出码非 0。

用法（需要读运行区；不改数据）：

    python -B tools\verify_runtime.py                       # 默认 D:\AsterAI
    python -B tools\verify_runtime.py --root <目录> --skip-smoke
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
# 自检会 import 运行区里的 agent_gui，别因此在别人目录里留下 __pycache__
sys.dont_write_bytecode = True


def sha16(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def size_mb(path):
    return os.path.getsize(path) / 1048576.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=r"D:\AsterAI")
    ap.add_argument("--skip-smoke", action="store_true", help="不做引擎冒烟（省 20~40 s）")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    bad = []
    print("运行区自检：", root)
    print("=" * 56)

    # ---------- 1. 骨架 121 ----------
    print("[骨架 121]")
    body = os.path.join(root, "agent_gui.py")
    if not os.path.isfile(body):
        bad.append("缺 agent_gui.py")
    else:
        with open(body, "rb") as f:
            lines = f.read().count(b"\n") + 1
        print(f"  主体        : agent_gui.py（{lines} 行，{size_mb(body):.1f} MB）")

    for name in ("aster_soul.json", "aster_memory.json", "aster_cloud.db"):
        p = os.path.join(root, name)
        if not os.path.isfile(p):
            bad.append(f"缺 {name}")
            print(f"  ❌ 缺 {name}")
        else:
            print(f"  {name:<20}: {os.path.getsize(p):,} B")

    os.environ["ASTER_HOME"] = root
    os.environ.pop("ASTER_ENGINE_DIR", None)
    sys.path.insert(0, root)
    import agent_gui as core  # noqa: E402

    soul = core.load_json(core.SOUL_JSON, {}) or {}
    mem = core.load_json(core.MEMORY_JSON, {}) or {}
    persona = soul.get("persona") or mem.get("persona") or ""
    _lb = soul.get("brain_label")       # 可能是字符串（新版）也可能是字典（早期工具写的）
    _label = (_lb.get("name") if isinstance(_lb, dict) else str(_lb or "")) or "默认"
    print(f"  灵魂        : persona {len(persona)} 字，后端={soul.get('active_backend')}，"
          f"label={_label}")
    if len(persona) < 100:
        bad.append("persona 过短")
    print(f"  本地记忆    : 对话 {len(mem.get('recent_dialogs') or [])} 条，"
          f"知识 {len(mem.get('knowledge_db') or [])} 条")
    ctx = None
    try:
        import sqlite3
        con = sqlite3.connect("file:%s?mode=ro" % core.CLOUD_DB, uri=True)
        ctx = con.cursor()
        integ = ctx.execute("PRAGMA integrity_check").fetchone()[0]
        facts = ctx.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        pairs = ctx.execute("SELECT COUNT(*) FROM training_pairs").fetchone()[0]
        print(f"  SQL 记忆    : facts {facts}，pairs {pairs}，integrity={integ}")
        if integ != "ok":
            bad.append("SQL integrity 不是 ok")
        con.close()
    except Exception as e:
        bad.append(f"SQL 打不开：{e}")
        print("  ❌ SQL 记忆：", e)

    # ---------- 2. 模型 B ----------
    print("[模型 B]")
    try:
        core.apply_brain_paths(soul)
    except Exception as e:
        print("  （apply_brain_paths 跳过：%s）" % e)
    st = core.brain_status()
    if not st.get("ok"):
        bad.append("brain_status 不完整")
        for p in st.get("problems") or []:
            print("  ❌", p)
    else:
        fp = core.brain_fingerprint(st["model"], deep=True)
        print(f"  引擎        : {os.path.basename(st['server'])} @ {st['engine_dir']}")
        print(f"  模型        : {fp['model']}（{fp['size'] / 1048576:.2f} MB，sha16={fp['sha256_16']}）")
        if fp["size"] < core.BRAIN_MIN_BYTES:
            bad.append("模型小于下限 512 MB")
    bound = soul.get("brain") or {}
    if bound.get("model"):
        cur = os.path.getsize(st["model"]) if st.get("ok") else None
        same = (cur is not None and bound.get("size") == cur)
        print(f"  绑定记录    : {bound.get('model')}，{int((bound.get('size') or 0) / 1048576)} MB"
              + ("" if same else "（与当前模型不一致）"))
    else:
        print("  绑定记录    : 无（还没启动过）")

    # mod 层
    print("[mod 层 M]")
    en = ((soul.get("mods") or {}).get("enabled") or [])
    miss = [m for m in en if not (os.path.isdir(os.path.join(core.MODS_DIR, m))
                                  or os.path.isfile(os.path.join(core.MODS_DIR, m + ".py")))]
    print("  启用        :", ", ".join(en) or "无")
    if miss:
        bad.append("mod 目录缺失：" + ", ".join(miss))
        print("  ❌ 缺失      :", ", ".join(miss))

    # ---------- 3. 本体（可执行体） ----------
    print("[本体]")
    for name in ("llama-server.exe",):
        p = os.path.join(core.ENGINE_DIR, name)
        print(f"  {name:<17}: {'✅ ' + str(os.path.getsize(p)) + ' B' if os.path.exists(p) else '❌ 缺'}")
        if not os.path.exists(p):
            bad.append(f"缺 {name}")
    dlls = [f for f in os.listdir(core.ENGINE_DIR) if f.lower().endswith(".dll")] if os.path.isdir(core.ENGINE_DIR) else []
    cuda = [d for d in os.listdir(core.ENGINE_DIR) if d.lower().startswith("cuda")] if os.path.isdir(core.ENGINE_DIR) else []
    print(f"  DLL         : {len(dlls)} 个；加速目录：{', '.join(cuda) or '无（走 CPU）'}")
    if len(dlls) < 5:
        bad.append("引擎 DLL 不完整")
    launcher = next((n for n in ("启动.bat", "launch.bat") if os.path.exists(os.path.join(root, n))), "")
    print(f"  启动脚本    : {launcher + ' 有' if launcher else '（无，可用 pythonw agent_gui.py）'}")

    # ---------- 4. 真机冒烟 ----------
    if not a.skip_smoke and st.get("ok"):
        print("[冒烟] 起引擎问两题（本地，不联网）")
        msg = os.path.join(root, "_verify_msg.json")
        with open(msg, "w", encoding="utf-8") as f:
            json.dump(["你是谁", "晚安，Aster"], f, ensure_ascii=False)
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        env.pop("ASTER_ENGINE_DIR", None)
        # 运行区可以只放应用本体（不带 tools\），此时用本脚本旁边的 aster_dev.py
        dev = os.path.join(os.path.dirname(os.path.abspath(__file__)), "aster_dev.py")
        args = [sys.executable, "-B", dev, "--home", root, "--batch", msg, "--real", "--trace"]
        r = subprocess.run(args, cwd=root, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=600)
        try:
            os.remove(msg)
        except OSError:
            pass
        replies = [ln.strip() for ln in (r.stdout or "").splitlines() if "reply:" in ln]
        for ln in replies:
            print("  ", ln)
        if len(replies) < 2:
            bad.append("冒烟没拿到两条回复")
        if any("Aster" not in x for x in replies[:1]):
            bad.append("身份回答不含 Aster")

    print("-" * 56)
    # 便携性：soul 里不能留绝对路径，否则整目录拷走会找不到模型（还可能静默退回旧底座）
    portable_bad = []
    for key in ("model_path", "engine_dir"):
        v = (soul.get(key) or "").strip()
        if v and os.path.isabs(v):
            portable_bad.append("%s 是绝对路径：%s" % (key, v))
    bi = soul.get("brain") or {}
    if (bi.get("engine_dir") or "").strip() and os.path.isabs(bi["engine_dir"]):
        portable_bad.append("brain.engine_dir 是绝对路径：%s" % bi["engine_dir"])
    if portable_bad:
        print("[便携] ⚠️ 仍不可搬移：")
        for b in portable_bad:
            print("  -", b)
        bad.extend("不可搬移：" + b for b in portable_bad)
    else:
        print("[便携] ✅ soul 里没有绝对路径（整目录可拷走）")

    if bad:
        print("结论：❌ 不完整")
        for b in bad:
            print("  -", b)
        return 1
    print("结论：✅ 骨架 / 模型 / 本体 均在运行区且可用")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
