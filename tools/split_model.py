# -*- coding: utf-8 -*-
"""把大模型切成「能放进 git 平台附件」的分卷，并生成合并脚本与校验清单。

背景（2026-11-27 实测的平台限制）：
- GitHub Release：单个附件 < 2 GiB，单 release 最多 1000 个附件，总量不限。
- GitHub LFS：单文件上限 2 GB（Free/Pro），免费额度只有 1 GB →
  2.16 GB 的模型**没法用 LFS**，只能走 Release 分卷。
- Gitee Release：单附件 ≤ 100 MB、仓库附件总量 ≤ 1 GB → 托不住 2.16 GB，别试。

用法：
    python tools/split_model.py D:\\AsterAI\\models\\aster-3b-next-beta.q4_K_M.gguf
    python tools/split_model.py <模型> --out dist --parts 2

产出（默认放在 <模型目录>\\..\\dist 或 --out）：
    aster-3b-next-beta.q4_K_M.gguf.part1 / .part2 ...
    aster-3b-next-beta.q4_K_M.gguf.split-manifest.json   # 每卷大小与 sha256
    aster-3b-next-beta.q4_K_M.gguf.join.bat              # 给用户的合并脚本（ASCII + CRLF）
"""
import argparse
import hashlib
import io
import json
import os
import sys

CHUNK = 8 * 1024 * 1024
# GitHub 单附件 2 GiB；留 100 MiB 余量，避免边界问题
DEFAULT_MAX = 2 * 1024 * 1024 * 1024 - 100 * 1024 * 1024


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fp:
        for block in iter(lambda: fp.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def split(src, out_dir, parts=None, max_bytes=DEFAULT_MAX):
    total = os.path.getsize(src)
    if parts is None:
        parts = max(2, -(-total // max_bytes))  # 向上取整
    size = -(-total // parts)                 # 每卷字节数（向上取整）
    if size > max_bytes:
        raise SystemExit("每卷 %d B 超过上限 %d B，请增加卷数" % (size, max_bytes))

    base = os.path.basename(src)
    os.makedirs(out_dir, exist_ok=True)
    made = []
    with open(src, "rb") as fin:
        for idx in range(1, parts + 1):
            name = "%s.part%d" % (base, idx)
            dst = os.path.join(out_dir, name)
            remain = size
            h = hashlib.sha256()
            with open(dst, "wb") as fout:
                while remain > 0:
                    block = fin.read(min(CHUNK, remain))
                    if not block:
                        break
                    h.update(block)
                    fout.write(block)
                    remain -= len(block)
            made.append({"name": name, "size": os.path.getsize(dst), "sha256": h.hexdigest()})
            print("  写出 %s  %.2f MB" % (name, os.path.getsize(dst) / 1048576))

    manifest = {
        "source": base,
        "size": total,
        "sha256": sha256_of(src),
        "parts": made,
        "join_windows": "copy /b " + "+".join(p["name"] for p in made) + " " + base,
        "join_linux": "cat " + " ".join(p["name"] for p in made) + " > " + base,
    }
    mpath = os.path.join(out_dir, base + ".split-manifest.json")
    with io.open(mpath, "w", encoding="utf-8", newline="\n") as fp:
        json.dump(manifest, fp, ensure_ascii=False, indent=2)

    # 合并脚本：全 ASCII + CRLF（cmd 在 GBK 下读 UTF-8 中文会截断命令）
    bat = os.path.join(out_dir, base + ".join.bat")
    names = "+".join(p["name"] for p in made)
    lines = [
        "@echo off",
        "setlocal",
        "cd /d \"%~dp0\"",
        "if exist \"%s\" goto verify" % base,
        "echo Merging %d parts ..." % len(made),
        "copy /b %s \"%s\" >nul" % (names, base),
        "if errorlevel 1 goto fail",
        ":verify",
        "echo.",
        "echo SHA256 should be:",
        "echo   %s" % manifest["sha256"],
        "echo Run:  certutil -hashfile \"%s\" SHA256" % base,
        "echo.",
        "pause",
        "exit /b 0",
        ":fail",
        "echo Merge failed. Make sure every part is in this folder.",
        "pause",
        "exit /b 1",
    ]
    with io.open(bat, "w", encoding="ascii", newline="\r\n") as fp:
        fp.write("\n".join(lines) + "\n")

    print("  清单 %s" % os.path.basename(mpath))
    print("  合并 %s" % os.path.basename(bat))
    print("  原文件 sha256 %s" % manifest["sha256"])
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description="把大模型切成 git 平台可托管的附件分卷")
    ap.add_argument("model", help="模型文件路径")
    ap.add_argument("--out", default=None, help="输出目录（默认 <模型目录>/../dist）")
    ap.add_argument("--parts", type=int, default=None, help="卷数（默认按上限自动算）")
    ap.add_argument("--max-bytes", type=int, default=DEFAULT_MAX, help="每卷上限字节数")
    args = ap.parse_args(argv)

    src = os.path.abspath(args.model)
    if not os.path.isfile(src):
        raise SystemExit("找不到文件：%s" % src)
    out_dir = args.out or os.path.join(os.path.dirname(os.path.dirname(src)), "dist")

    print("源文件 %s  %.2f MB" % (src, os.path.getsize(src) / 1048576))
    print("输出目录 %s" % out_dir)
    split(src, out_dir, args.parts, args.max_bytes)
    print("完成。上传每个 .partN 到 GitHub Release 附件，README 里给 .join.bat 的用法。")


if __name__ == "__main__":
    sys.exit(main())
