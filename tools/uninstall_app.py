#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AsterAI 卸载程序：默认只清快捷方式/图标/卸载项，不碰 home 里的数据。

用法：
    python tools\\uninstall_app.py          # 交互确认后卸载外壳
    python tools\\uninstall_app.py --yes    # 无确认（卸载项走这个）
    python tools\\uninstall_app.py --purge-data --yes  # 连 home 一起删（危险，需二次确认）
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import register_app  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=os.environ.get("ASTER_HOME", r"D:\AsterAI"))
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--purge-data", action="store_true")
    ap.add_argument("--purge-icon", action="store_true", default=True)
    args = ap.parse_args()

    if not args.yes:
        print("将删除：桌面/开始菜单快捷方式、系统盘图标、注册表卸载项。")
        print("不会删除：" + args.home)
        if input("继续？输入 yes：").strip().lower() != "yes":
            print("已取消")
            return 1

    ns = argparse.Namespace(localappdata="", desktop_dir="", startmenu_dir="",
                            purge_icon=args.purge_icon, dry_run=False)
    out = register_app.unregister(ns)

    if args.purge_data:
        home = os.path.abspath(args.home)
        if not args.yes:
            print("已跳过数据删除（--purge-data 必须配 --yes）")
        elif input(f"真的要删除数据目录 {home} 吗？再输入 DELETE：").strip() != "DELETE":
            print("已跳过数据删除")
        else:
            shutil.rmtree(home, ignore_errors=True)
            out["removed"].append(home)

    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
