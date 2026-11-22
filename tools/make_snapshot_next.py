# -*- coding: utf-8 -*-
"""把 Aster 3.5B（Aster NEXT-beta 预览版）打成一份可启动的快照。

用法：
    python -B _diag/make_snapshot_next.py

产物：D:\\Aser_AI-V,BETA,KV\\AsterAI-NEXT-beta1\\
    app\\      工作区源码（不含 .git / dist / 缓存）
    data\\     运行区数据副本（soul / memory / db / training_data）
    engine\\   独立引擎（llama-server + DLL + 3.5B 模型）
    启动.bat / VERSION.txt / SNAPSHOT.md / MODEL_CARD.md / checksums.sha256
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

WS = r"D:\office\AsterAI"
RUNTIME = r"D:\Aster_AI\Aster_AI-code"
NEXT_ENGINE = r"D:\office\_next_engine"
DEST_ROOT = r"D:\Aser_AI-V,BETA,KV\AsterAI-NEXT-beta1"

EXCLUDE_DIRS = {".git", "dist", "build", "__pycache__", ".testtmp", "_backups", "assets_old"}
EXCLUDE_EXT = {".pyc", ".log", ".bak"}
DATA_FILES = ("aster_soul.json", "aster_memory.json", "aster_cloud.db", "training_data.jsonl")


def log(msg):
    print(msg, flush=True)


def ignore(directory, names):
    out = set()
    for n in names:
        p = os.path.join(directory, n)
        if os.path.isdir(p) and n in EXCLUDE_DIRS:
            out.add(n)
        elif os.path.isfile(p) and (os.path.splitext(n)[1] in EXCLUDE_EXT or ".bak-" in n):
            out.add(n)
        elif os.path.isdir(p) and n.startswith("_backup"):
            out.add(n)
    return out


def copytree(src, dst, extra_ignore=None):
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=extra_ignore or ignore)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    t0 = time.time()
    if os.path.isdir(DEST_ROOT):
        log("目标已存在，先删除：%s" % DEST_ROOT)
        shutil.rmtree(DEST_ROOT)
    os.makedirs(DEST_ROOT)

    # 1) app
    log("[1/5] 复制源码 app\\ ...")
    copytree(WS, os.path.join(DEST_ROOT, "app"))

    # 2) data
    log("[2/5] 复制数据 data\\ ...")
    data_dir = os.path.join(DEST_ROOT, "data")
    os.makedirs(data_dir)
    for name in DATA_FILES:
        src = os.path.join(RUNTIME, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(data_dir, name))
    soul_path = os.path.join(data_dir, "aster_soul.json")
    with open(soul_path, "r", encoding="utf-8") as f:
        soul = json.load(f)
    soul["active_backend"] = "hybrid"
    soul["local_ready"] = True
    soul["brain_label"] = "Aster 3.5B v0.1.0-next · powered by Aster NEXT-beta"
    with open(soul_path, "w", encoding="utf-8") as f:
        json.dump(soul, f, ensure_ascii=False, indent=2)

    # 3) engine
    log("[3/5] 复制引擎 engine\\（约 2.7 GB，稍慢）...")
    copytree(NEXT_ENGINE, os.path.join(DEST_ROOT, "engine"))

    # 4) 启动脚本与说明
    log("[4/5] 写启动脚本与说明 ...")
    root = DEST_ROOT
    bat = (
        "@echo off\n"
        "chcp 65001 >nul\n"
        "set \"ASTER_HOME=%~dp0data\"\n"
        "set \"ASTER_ENGINE_DIR=%~dp0engine\"\n"
        "set \"PYW=\"\n"
        "for /f \"delims=\" %%i in ('where pythonw.exe 2^>nul') do if not defined PYW set \"PYW=%%i\"\n"
        "if not defined PYW if exist \"D:\\Dev\\Python\\pythonw.exe\" set \"PYW=D:\\Dev\\Python\\pythonw.exe\"\n"
        "if not defined PYW (\n"
        "  echo [x] 没找到 pythonw.exe：请把 Python 加入 PATH，或把 D:\\Dev\\Python\\pythonw.exe 放到 PATH 里。\n"
        "  pause\n"
        "  exit /b 1\n"
        ")\n"
        "start \"\" \"%PYW%\" \"%~dp0app\\agent_gui.py\"\n"
    )
    with open(os.path.join(root, "启动.bat"), "w", encoding="gbk", newline="\r\n") as f:
        f.write(bat)

    version = (
        "AsterAI 快照 · Aster 3.5B · powered by Aster NEXT-beta（预览）\n"
        "版本号      : 0.1.0-next（模型）/ 1.0.6-beta（应用）\n"
        "快照时间    : %s\n"
        "模型文件    : engine\\models\\aster-3b-v1.0.0.q4_K_M.gguf\n"
        "模型 SHA256 : 3B2399F85289332226A32A6940CB7330E7930F8A84008123722A0188CBCAD4B2\n"
        "规模        : 3.47B 参数（41 层，Q4_K_M，2.16 GB）\n"
        "来源提交    : a6439fa（工作区 release/next，含 brain_label 与自我认知修复）\n"
        "性质        : 预览快照，未经实机长跑验证；回退见 SNAPSHOT.md\n"
    ) % time.strftime("%Y-%m-%d %H:%M")
    with open(os.path.join(root, "VERSION.txt"), "w", encoding="utf-8") as f:
        f.write(version)

    shutil.copy2(os.path.join(WS, "docs", "models", "Aster-3.5B-blood1.md"),
                 os.path.join(root, "MODEL_CARD.md"))
    shutil.copy2(os.path.join(WS, "docs", "archive", "2026-11-22-pause.md"),
                 os.path.join(root, "SNAPSHOT.md"))

    # 5) 校验清单
    log("[5/5] 生成 checksums.sha256 ...")
    lines = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in ("__pycache__",)]
        for fn in filenames:
            if fn == "checksums.sha256":
                continue
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, root).replace("\\", "/")
            lines.append("%s  %s" % (sha256(p), rel))
    with open(os.path.join(root, "checksums.sha256"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    total = sum(os.path.getsize(os.path.join(dp, f))
                for dp, _, fs in os.walk(root) for f in fs)
    count = sum(len(fs) for _, _, fs in os.walk(root))
    log("完成：%d 个文件，%.2f GB，用时 %.1f s" % (count, total / (1 << 30), time.time() - t0))
    log("位置：%s" % root)


if __name__ == "__main__":
    sys.exit(main())
