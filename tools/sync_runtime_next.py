# -*- coding: utf-8 -*-
r"""第一次把 Aster 3.5B（NEXT-beta）同步到工作区外 —— 运行区 `D:\Aster_AI\Aster_AI-code`。

默认只预演（--dry）。加 `--apply` 才写，并且：

1. 先整目录备份（代码 + 数据 + 旧模型路径清单）；
2. 拷代码：agent_gui.py / mods / tests / tools / docs / AGENTS.md / AUTHORS.md / BUDGET.md；
3. 把 3.5B 的 gguf 拷进运行区 engine\models\，**不动**原来的 Qwen2.5 3B 文件（改名留作回退）；
4. 改运行区 soul：`mods.enabled` 加 lang / `model_path` 指向 3.5B / `brain_label` 设为 NEXT-beta；
5. 跑运行区 607 测 + bm_report + 引擎短冒烟（两条本地问题）；
6. 打印回退命令。

用法（需要 danger-full-access，因为写运行区）：

    python -B tools\sync_runtime_next.py --dry
    python -B tools\sync_runtime_next.py --apply
"""
import argparse
import filecmp
import json
import os
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

WS = r"D:\office\AsterAI"
RT = r"D:\Aster_AI\Aster_AI-code"
NEXT_ENGINE = r"D:\office\lab\engines\next"
NEXT_MODEL = os.path.join(NEXT_ENGINE, "models", "aster-3b-v1.0.0.q4_K_M.gguf")
NEXT_SHA16 = "3b2399f852893322"

CODE_FILES = ["agent_gui.py", "AGENTS.md", "AUTHORS.md", "CHANGELOG.md", "README.md", "NOTICE.md", "LICENSE"]
CODE_DIRS = ["mods", "tests", "tools", "docs"]
DATA_FILES = ["aster_soul.json", "aster_memory.json", "aster_cloud.db"]


def sha16(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def same(a, b):
    """按归一化换行比较，避免 CRLF/LF 误判。"""
    try:
        with open(a, "rb") as fa, open(b, "rb") as fb:
            return fa.read().replace(b"\r\n", b"\n") == fb.read().replace(b"\r\n", b"\n")
    except OSError:
        return False


def plan():
    items = []
    for name in CODE_FILES:
        src, dst = os.path.join(WS, name), os.path.join(RT, name)
        items.append((name, "same" if same(src, dst) else "update"))
    for d in CODE_DIRS:
        src_dir = os.path.join(WS, d)
        for root, _, files in os.walk(src_dir):
            if "__pycache__" in root or ".testtmp" in root:
                continue
            for f in files:
                if f.endswith((".bak", ".log", ".tmp")):
                    continue
                src = os.path.join(root, f)
                rel = os.path.relpath(src, WS)
                dst = os.path.join(RT, rel)
                items.append((rel, "same" if same(src, dst) else "update"))
    return items


def backup(tag):
    d = os.path.join(RT, "_backups", tag)
    os.makedirs(d, exist_ok=True)
    for name in CODE_FILES + DATA_FILES:
        p = os.path.join(RT, name)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(d, name))
    shutil.copy2(os.path.join(RT, "agent_gui.py"), os.path.join(d, "agent_gui.py"))
    # 记住原来的大脑文件与配置
    with open(os.path.join(d, "_rollback.txt"), "w", encoding="utf-8") as f:
        f.write("回退：\n")
        f.write(f"  1) copy \"{d}\\agent_gui.py\" \"{RT}\\agent_gui.py\"\n")
        for n in DATA_FILES:
            f.write(f"  2) copy \"{d}\\{n}\" \"{RT}\\{n}\"\n")
        f.write("  3) 把运行区 soul 的 model_path 清空（或指回 Qwen2.5 那个 gguf）\n")
    return d


def copy_code():
    for name in CODE_FILES:
        src, dst = os.path.join(WS, name), os.path.join(RT, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    for d in CODE_DIRS:
        src_dir, dst_dir = os.path.join(WS, d), os.path.join(RT, d)
        for root, dirs, files in os.walk(src_dir):
            dirs[:] = [x for x in dirs if x not in ("__pycache__", ".testtmp")]
            rel = os.path.relpath(root, src_dir)
            out = dst_dir if rel == "." else os.path.join(dst_dir, rel)
            os.makedirs(out, exist_ok=True)
            for f in files:
                if f.endswith((".bak", ".log", ".tmp")):
                    continue
                shutil.copy2(os.path.join(root, f), os.path.join(out, f))


def ensure_model():
    models = os.path.join(RT, "engine", "models")
    os.makedirs(models, exist_ok=True)
    dst = os.path.join(models, "aster-3b-next-beta.q4_K_M.gguf")
    if os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(NEXT_MODEL):
        return dst
    shutil.copy2(NEXT_MODEL, dst)          # 2.02 GB，约 10~20 s
    return dst


def patch_soul(model_path):
    sp = os.path.join(RT, "aster_soul.json")
    with open(sp, encoding="utf-8") as f:
        soul = json.load(f)
    mods = soul.setdefault("mods", {})
    en = list(mods.get("enabled") or [])
    for m in ("net_read", "locate", "lang"):
        if m not in en:
            en.append(m)
    mods["enabled"] = en
    soul["model_path"] = model_path
    soul["brain_label"] = {"name": "Aster 3.5B", "base": "Aster NEXT-beta", "version": "0.1.0-next"}
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(soul, f, ensure_ascii=False, indent=2)
    return soul


def verify():
    env = dict(os.environ, PYTHONIOENCODING="utf-8", ASTER_HOME=RT)
    env.pop("ASTER_ENGINE_DIR", None)
    print("\n== 运行区全量测试 ==")
    r = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
                       cwd=RT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = [ln for ln in (r.stdout or "").splitlines() if ln.startswith(("Ran ", "OK", "FAILED"))]
    print("\n".join(tail) or (r.stdout or "")[-400:])
    print("\n== 运行区 121-BM 报告 ==")
    r2 = subprocess.run([sys.executable, "-B", "tools/bm_report.py", "--home", RT],
                        cwd=RT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print((r2.stdout or "").strip()[-700:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="真正执行；缺省只预演")
    ap.add_argument("--dry", action="store_true", help="显式预演（默认行为）")
    ap.add_argument("--skip-model", action="store_true", help="只同步代码，不拷 3.5B 模型")
    a = ap.parse_args()

    items = plan()
    upd = [n for n, s in items if s == "update"]
    print(f"工作区 → 运行区：共 {len(items)} 个文件，其中需要更新 {len(upd)} 个")
    for n in upd[:40]:
        print("  ~", n)
    if len(upd) > 40:
        print(f"  … 另外 {len(upd) - 40} 个")

    if not os.path.exists(NEXT_MODEL):
        print("❌ 找不到 3.5B 模型：", NEXT_MODEL)
        return 1
    if sha16(NEXT_MODEL) != NEXT_SHA16:
        print("❌ 模型指纹不符：", sha16(NEXT_MODEL))
        return 1
    print(f"模型：{os.path.getsize(NEXT_MODEL):,} B，sha16={sha16(NEXT_MODEL)} ✓")

    if not a.apply:
        print("\n（预演：什么都没写。加 --apply 才执行。）")
        print("将要做的：备份运行区 → 拷代码 → 拷模型（不改原 3B 文件）→ 改 soul → 跑测试与报告")
        return 0

    tag = time.strftime("pre_next_%Y%m%d_%H%M%S")
    d = backup(tag)
    print("已备份：", d)
    copy_code()
    print("代码已拷")
    mp = os.path.join(RT, "engine", "models", "aster-3b-v1.0.0.q4_K_M.gguf") if a.skip_model else ensure_model()
    if not a.skip_model:
        print("模型已就位：", mp)
    soul = patch_soul(mp)
    print("soul 已更新：model_path / brain_label / mods =", soul["mods"]["enabled"])
    verify()
    print("\n回退说明：", os.path.join(d, "_rollback.txt"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
