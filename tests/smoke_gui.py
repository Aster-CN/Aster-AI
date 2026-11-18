# -*- coding: utf-8 -*-
"""GUI 冒烟测试：真开一次 Tk 窗口，走一遍面板和指令，再自己关掉。

需要桌面会话（Windows 本机跑即可）。它只做结构检查，不联网、不调用后端：
    python tests/smoke_gui.py
"""

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import tkinter as tk  # noqa: E402
import agent_gui as core  # noqa: E402


def pump(root, times=20):
    for _ in range(times):
        root.update()
        time.sleep(0.03)


def main():
    root = tk.Tk()
    app = core.AI_Agent(root)
    pump(root)

    for opener in ("open_mod_panel", "open_cmd_panel", "open_set_panel"):
        getattr(app, opener)()
        pump(root, 8)
        print("panel ok:", opener)

    for cmd in ("/诊断", "/mods", "/帮助", "/查看记忆", "/记忆库"):
        app.handle_cmd(cmd)
        pump(root, 5)
        print("cmd ok:", cmd)

    ok, err = app.mods.load("net_read")
    print("load net_read:", ok, err)
    print("hooks:", app.mods.records.get("net_read", {}).get("hooks"))
    print("commands:", sorted(app.mods.commands()))
    print("early reply:", app.mods.try_early_reply("你好"))
    print("compat:", [(r["id"], r["ok"]) for r in app.mods.check_compat()])
    app.mods.unload("net_read")
    pump(root, 5)

    title = root.title()
    print("title:", title)
    assert core.APP_VERSION in title, title
    root.destroy()
    print("SMOKE OK")


if __name__ == "__main__":
    main()
