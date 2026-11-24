# -*- coding: utf-8 -*-
r"""Aster 目录整理：只清「可再生」的东西，数据和备份一律不动。

清理项：
- `__pycache__/`、`.testtmp/`
- 陈旧的 `llama-server.log`、`llama-server.pid`、`*.tmp`
- 仓库根上被 git 忽略的旧打包目录（移到 `lab\pkg\`，不删）

保留项（只在报告里列出，不动）：
- `*.bak` / `*.bak-*` 数据备份
- `engine\\models\\*.gguf`（回退要用）
- `aster_*.json` / `*.db`（灵魂、记忆、SQL 库）

用法：

    python -B tools\\tidy.py --root D:\\office\\AsterAI              # 预演
    python -B tools\\tidy.py --root D:\\office\\AsterAI --apply
    python -B tools\\tidy.py --root D:\\Aster_AI\\Aster_AI-code --apply
"""
import argparse
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PACKED = ("AsterAI-v1.0.0-beta", "AsterAI-v1.0.2-beta", "AsterAI-v1.0.5-beta")
KEEP_EXT = (".bak", ".json", ".db", ".gguf", ".jsonl", ".md")
WS_PARK = r"D:\office\lab\pkg"


def dir_size(p):
    total = 0
    for root, _, files in os.walk(p):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    print("整理：", root, "（%s）" % ("执行" if a.apply else "预演"))
    print("=" * 56)
    freed = 0
    acted = []

    # 1. __pycache__ / .testtmp
    for base, dirs, _ in os.walk(root):
        for d in list(dirs):
            if d in ("__pycache__", ".testtmp"):
                p = os.path.join(base, d)
                sz = dir_size(p)
                print(f"  - {os.path.relpath(p, root)}  {sz / 1024:.0f} KB")
                if a.apply:
                    shutil.rmtree(p, ignore_errors=True)
                freed += sz
                acted.append(os.path.relpath(p, root))
                dirs.remove(d)

    # 2. 陈旧引擎日志/pid/tmp
    for name in ("llama-server.log", "llama-server.pid", "deepseek.log"):
        p = os.path.join(root, name)
        if os.path.isfile(p):
            sz = os.path.getsize(p)
            print(f"  - {name}  {sz / 1024:.0f} KB")
            if a.apply:
                os.remove(p)
            freed += sz
            acted.append(name)
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "engine", "mods")]
        for f in files:
            if f.endswith(".tmp"):
                p = os.path.join(base, f)
                sz = os.path.getsize(p)
                print(f"  - {os.path.relpath(p, root)}  {sz} B")
                if a.apply:
                    os.remove(p)
                freed += sz

    # 3. 根目录旧打包目录：移到 lab\pkg（不删）
    for name in PACKED:
        p = os.path.join(root, name)
        if not os.path.isdir(p):
            continue
        sz = dir_size(p)
        dst = os.path.join(WS_PARK, name)
        print(f"  > {name}  {sz / 1048576:.1f} MB → {dst}")
        if a.apply:
            os.makedirs(WS_PARK, exist_ok=True)
            if os.path.isdir(dst):
                dst = dst + "_" + str(int(sz))
            shutil.move(p, dst)

    # 4. 只报告：备份与模型
    baks, baks_sz = [], 0
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        for f in files:
            if ".bak" in f:
                p = os.path.join(base, f)
                baks.append(os.path.relpath(p, root))
                baks_sz += os.path.getsize(p)
    models = []
    md = os.path.join(root, "engine", "models")
    if os.path.isdir(md):
        for f in os.listdir(md):
            if f.lower().endswith(".gguf"):
                models.append((f, os.path.getsize(os.path.join(md, f)) / 1048576))

    print("-" * 56)
    print(f"可释放：{freed / 1048576:.2f} MB（{len(acted)} 项）")
    print(f"保留的数据备份：{len(baks)} 个，{baks_sz / 1024:.0f} KB")
    print("保留的模型：" + ("、".join(f"{n}（{s:.0f} MB）" for n, s in models) or "无"))
    if not a.apply:
        print("（预演：什么都没删。加 --apply 执行。）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
