#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AsterAI 卸载程序。

默认只清「外壳」：桌面/开始菜单快捷方式、系统盘图标、HKCU 卸载项——**不动 home 数据**。
需要彻底卸载（程序目录 + 数据 + 外壳）时用 --purge-all：
    python tools\\uninstall_app.py --purge-all --yes
程序目录正在被自己占用，所以删除走一条「延时自删」的独立 cmd（ping 等待后 rmdir）。

安全闸：
- home 必须是盘符下的子目录（拒绝 C:\\、D:\\ 这类根）；
- home 里要有 AsterAI 的标记（aster_soul.json 或 VERSION），否则要 --force；
- --purge-all 必须带 --yes；交互模式下还要输入 DELETE。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import register_app  # noqa: E402


def looks_like_home(home: str) -> bool:
    markers = ("aster_soul.json", "VERSION", "agent_gui.py", "AsterAI-NEXT-Me.exe")
    return any(os.path.exists(os.path.join(home, m)) for m in markers)


def is_drive_root(home: str) -> bool:
    drive, tail = os.path.splitdrive(os.path.abspath(home))
    return tail in ("", os.sep)


def schedule_self_delete(home: str) -> None:
    """延时删除自身目录：独立进程，避免删到正在运行的文件。"""
    cmd = f'ping -n 4 127.0.0.1 >nul & rmdir /s /q "{home}"'
    subprocess.Popen(["cmd", "/c", cmd], close_fds=True,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=os.environ.get("ASTER_HOME", r"D:\AsterAI"))
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--purge-data", action="store_true", help="删 home（含数据）")
    ap.add_argument("--purge-all", action="store_true", help="删 home（程序+数据）+ 外壳")
    ap.add_argument("--purge-icon", action="store_true", default=True)
    ap.add_argument("--force", action="store_true", help="home 缺少标记文件也允许删")
    ap.add_argument("--localappdata", default="", help="覆盖 LOCALAPPDATA 环境变量（影子实验用）")
    ap.add_argument("--desktop-dir", default="", help="覆盖桌面目录（影子实验用）")
    ap.add_argument("--startmenu-dir", default="", help="覆盖开始菜单目录（影子实验用）")
    ap.add_argument("--no-registry", action="store_true", help="影子实验：不碰真实注册表")
    args = ap.parse_args()
    home = os.path.abspath(args.home)

    purge = args.purge_data or args.purge_all
    if purge:
        if is_drive_root(home):
            print(f"拒绝：{home} 是盘符根目录，不像 AsterAI 安装目录。")
            return 2
        if not looks_like_home(home) and not args.force:
            print(f"拒绝：{home} 里没有 AsterAI 标记文件（加 --force 可强制）。")
            return 2

    if not args.yes:
        print("将删除：桌面/开始菜单快捷方式、系统盘图标、注册表卸载项。")
        print("home：" + home + ("（--purge-all：程序与数据一起删）" if purge else "（保留）"))
        if input("继续？输入 yes：").strip().lower() != "yes":
            print("已取消")
            return 1
        if purge and input(f"确认彻底删除 {home}？再输入 DELETE：").strip() != "DELETE":
            print("已取消（数据未删）")
            return 1

    ns = argparse.Namespace(localappdata=args.localappdata, desktop_dir=args.desktop_dir,
                            startmenu_dir=args.startmenu_dir,
                            purge_icon=args.purge_icon, dry_run=False,
                            no_registry=args.no_registry)
    out = register_app.unregister(ns)

    if purge:
        if args.yes:
            # 程序目录若就是当前脚本所在目录，交给延时自删
            if os.path.abspath(HERE).startswith(home + os.sep) or os.path.abspath(HERE) == home:
                schedule_self_delete(home)
                out["removed"].append(home + "（延时删除）")
            else:
                shutil.rmtree(home, ignore_errors=True)
                out["removed"].append(home)
        else:
            print("已跳过数据删除（--purge 必须配 --yes）")

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
