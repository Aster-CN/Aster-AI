#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AsterAI 注册脚本：把图标放到系统盘、建桌面/开始菜单快捷方式、写卸载项（HKCU）。

只写三处，都可回滚：
  1. %LOCALAPPDATA%\\AsterAI\\AsterAI.ico（ico 在系统盘，.lnk 才不会白图标）
  2. 桌面 + 开始菜单快捷方式
  3. HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AsterAI

用法：
    python tools\\register_app.py                 # 注册（可重复执行，覆盖旧快捷方式）
    python tools\\register_app.py --check         # 只报告现状
    python tools\\register_app.py --uninstall     # 反注册（保留 home 数据）
    python tools\\register_app.py --dry-run       # 只打印将做什么
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import win_shortcut  # noqa: E402

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_ICO = os.path.join(APP_DIR, "assets", "AsterAI.ico")
LNK_NAME = "Aster_AI.lnk"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\AsterAI"


def _version(home: str) -> str:
    for name in ("VERSION", "version.txt"):
        path = os.path.join(home, name)
        if os.path.exists(path):
            try:
                return open(path, encoding="utf-8").read().strip() or "0.0.0"
            except OSError:
                pass
    return "0.0.0"


def paths(args):
    local = args.localappdata or os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "AsterAI")
    desktop = args.desktop_dir or os.path.join(os.path.expanduser("~"), "Desktop")
    start = args.startmenu_dir or os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                                               "Microsoft", "Windows", "Start Menu", "Programs", "AsterAI")
    return {
        "ico": os.path.join(local, "AsterAI.ico"),
        "local_dir": local,
        "desktop_lnk": os.path.join(desktop, LNK_NAME),
        "start_lnk": os.path.join(start, "Aster AI.lnk"),
        "start_dir": start,
    }


def _pythonw(python: str) -> str:
    """快捷方式优先用 pythonw（无黑窗）。"""
    if python.lower().endswith("python.exe"):
        cand = python[:-len("python.exe")] + "pythonw.exe"
        if os.path.exists(cand):
            return cand
    return python


def register(args) -> dict:
    p = paths(args)
    python = _pythonw(args.python or sys.executable)
    home = os.path.abspath(args.home)
    entry = os.path.join(home, "agent_gui.py")
    result = {"ico": p["ico"], "desktop": p["desktop_lnk"], "startmenu": p["start_lnk"],
              "uninstall_key": UNINSTALL_KEY, "dry_run": bool(args.dry_run)}
    if args.dry_run:
        result["actions"] = ["copy ico", "create desktop lnk", "create start menu lnk", "write HKCU uninstall key"]
        return result

    if not os.path.exists(SRC_ICO):
        raise SystemExit(f"找不到图标：{SRC_ICO}")
    if not os.path.exists(entry):
        raise SystemExit(f"找不到入口：{entry}（--home 指错了？）")

    os.makedirs(p["local_dir"], exist_ok=True)
    shutil.copy2(SRC_ICO, p["ico"])

    for lnk in (p["desktop_lnk"], p["start_lnk"]):
        win_shortcut.create_shortcut(lnk, python, f'"{entry}"', home,
                                     p["ico"], "Aster AI (Xing AI)")

    if args.no_registry is False:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            values = {
                "DisplayName": "AsterAI NEXT Me",
                "DisplayVersion": _version(home),
                "DisplayIcon": p["ico"],
                "InstallLocation": home,
                "Publisher": "AsterAI / Aster-ded",
                "UninstallString": f'"{args.python or sys.executable}" "{os.path.join(home, "tools", "uninstall_app.py")}"',
                "QuietUninstallString": f'"{args.python or sys.executable}" "{os.path.join(home, "tools", "uninstall_app.py")}" --yes',
                "NoModify": 1,
                "NoRepair": 1,
            }
            for k, v in values.items():
                winreg.SetValueEx(key, k, 0, winreg.REG_SZ if isinstance(v, str) else winreg.REG_DWORD, v)
    result["version"] = _version(home)
    return result


def unregister(args) -> dict:
    p = paths(args)
    removed = []
    for lnk in (p["desktop_lnk"], p["start_lnk"]):
        if os.path.exists(lnk):
            os.remove(lnk)
            removed.append(lnk)
    try:
        os.rmdir(p["start_dir"])
    except OSError:
        pass
    if not args.dry_run and not getattr(args, "no_registry", False):
        import winreg
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
            removed.append("HKCU\\" + UNINSTALL_KEY)
        except FileNotFoundError:
            pass
        if args.purge_icon and os.path.isdir(p["local_dir"]):
            shutil.rmtree(p["local_dir"], ignore_errors=True)
            removed.append(p["local_dir"])
    return {"removed": removed, "dry_run": bool(args.dry_run)}


def check(args) -> dict:
    p = paths(args)
    import winreg
    out = {"ico_exists": os.path.exists(p["ico"]), "desktop_exists": os.path.exists(p["desktop_lnk"]),
           "startmenu_exists": os.path.exists(p["start_lnk"]), "uninstall_key": False,
           "desktop": None, "startmenu": None, "problems": []}
    if out["desktop_exists"]:
        out["desktop"] = win_shortcut.read_shortcut(p["desktop_lnk"])
        if not os.path.exists(out["desktop"]["target"]):
            out["problems"].append("桌面快捷方式目标不存在")
        if not out["desktop"]["icon"].lower().startswith(os.path.abspath(p["local_dir"]).lower()):
            out["problems"].append("桌面快捷方式图标不在系统盘")
    else:
        out["problems"].append("桌面快捷方式缺失")
    if out["startmenu_exists"]:
        out["startmenu"] = win_shortcut.read_shortcut(p["start_lnk"])
    else:
        out["problems"].append("开始菜单快捷方式缺失")
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY):
            out["uninstall_key"] = True
    except FileNotFoundError:
        out["problems"].append("卸载项缺失")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", default=sys.executable, help="快捷方式用的解释器")
    ap.add_argument("--home", default=os.environ.get("ASTER_HOME", r"D:\AsterAI"))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-registry", action="store_true")
    ap.add_argument("--purge-icon", action="store_true", help="卸载时连 %%LOCALAPPDATA%%\\AsterAI 一起删")
    ap.add_argument("--localappdata", default="")
    ap.add_argument("--desktop-dir", default="")
    ap.add_argument("--startmenu-dir", default="")
    args = ap.parse_args()

    if args.check:
        out = check(args)
    elif args.uninstall:
        out = unregister(args)
    else:
        out = register(args)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if not out.get("problems") else 1


if __name__ == "__main__":
    raise SystemExit(main())
