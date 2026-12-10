#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 GUI 打成免安装的 PyInstaller 单目录包（自带 Python 运行时）。

用法（在仓库根目录）：
    python tools\\build_release.py            # 出包到 dist\\AsterAI-NEXT-Me\\
    python tools\\build_release.py --zip      # 再压成 zip

产物：
    dist\\AsterAI-NEXT-Me\\AsterAI-NEXT-Me.exe   双击即用，无需 Python
    dist\\AsterAI-NEXT-Me\\...                    运行时、依赖、脚本
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "Aster-models-NEXT-Me-Q4-v0.1.0"
DATA = [
    "companion_module.py",
    "crisis_gate.py",
    "facts_121.py",
    "model_fetch.py",
    "VERSION",
    "latest.json",
    "README.md",
]


def main() -> int:
    os.chdir(ROOT)
    datas = []
    for rel in DATA:
        p = os.path.join(ROOT, rel)
        if os.path.exists(p):
            datas += ["--add-data", f"{rel}{os.pathsep}."]
    tools_dir = os.path.join(ROOT, "tools")
    for f in sorted(os.listdir(tools_dir)):
        if f.endswith(".py"):
            rel = os.path.join("tools", f)
            datas += ["--add-data", f"{rel}{os.pathsep}tools"]

    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
           "--windowed", "--name", NAME,
           "--icon", os.path.join("assets", "AsterAI.ico"),
           "--distpath", "dist", "--workpath", "build"] + datas + ["agent_gui.py"]
    print("build:", " ".join(cmd[:12]), "...")
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        print("PyInstaller 失败，退出码", r.returncode)
        return r.returncode

    out = os.path.join(ROOT, "dist", NAME)
    # 版本清单要放在 exe 旁边（自检/更新检查都从 home 读）
    for f in ("VERSION", "latest.json"):
        src = os.path.join(ROOT, f)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(out, f))
    exe = os.path.join(out, f"{NAME}.exe")
    print("exe:", exe, os.path.getsize(exe) if os.path.exists(exe) else "缺失")
    total = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(out) for f in fs)
    print(f"单目录总大小: {total / 1024 / 1024:.1f} MB")

    if "--zip" in sys.argv:
        zpath = os.path.join(ROOT, "dist", f"{NAME}-windows-x64.zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for d, _, fs in os.walk(out):
                for f in fs:
                    full = os.path.join(d, f)
                    z.write(full, os.path.relpath(full, os.path.join(ROOT, "dist")))
        print("zip:", zpath, f"{os.path.getsize(zpath) / 1024 / 1024:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
