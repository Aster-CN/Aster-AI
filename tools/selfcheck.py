#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AsterAI 自检：只读体检，不修任何东西。

用法：
    python tools\\selfcheck.py              # 文本报告
    python tools\\selfcheck.py --json       # 机器可读
    python tools\\selfcheck.py --no-net     # 跳过在线版本检查
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import register_app  # noqa: E402


def _load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return None


def run(home: str, net: bool = True) -> dict:
    items = []

    def add(name, ok, detail="", fatal=True):
        items.append({"name": name, "ok": bool(ok), "detail": detail, "fatal": fatal})

    add("运行区存在", os.path.isdir(home), home)
    entry = os.path.join(home, "agent_gui.py")
    exe_entry = os.path.join(home, "AsterAI-NEXT-Me.exe")
    if not os.path.exists(entry) and os.path.exists(exe_entry):
        entry = exe_entry
    add("GUI 入口", os.path.exists(entry), entry)

    soul_path = os.path.join(home, "aster_soul.json")
    soul = _load_json(soul_path)
    add("soul 可解析", soul is not None, soul_path)

    raw_model = str(soul.get("model_path") or "") if isinstance(soul, dict) else ""
    model = os.path.join(home, raw_model) if raw_model else ""
    raw_engine = str(soul.get("engine_dir") or "") if isinstance(soul, dict) else ""
    engine = os.path.join(home, raw_engine) if raw_engine else os.path.join(home, "engine")
    model_ok = bool(model) and os.path.exists(model) and model.lower().endswith(".gguf")
    add("模型文件", model_ok,
        (f"{model}（{os.path.getsize(model) / 1e9:.2f} GB）" if model_ok else (model or "未配置 model_path")))

    server = os.path.join(engine, "llama-server.exe") if engine else ""
    add("推理引擎", bool(server) and os.path.exists(server), server or engine or "未配置 engine_dir")

    p = register_app.paths(argparse.Namespace(localappdata="", desktop_dir="", startmenu_dir=""))
    add("系统盘图标", os.path.exists(p["ico"]), p["ico"], fatal=False)
    add("桌面快捷方式", os.path.exists(p["desktop_lnk"]), p["desktop_lnk"], fatal=False)
    add("开始菜单快捷方式", os.path.exists(p["start_lnk"]), p["start_lnk"], fatal=False)

    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, register_app.UNINSTALL_KEY):
            add("卸载项", True, "HKCU\\" + register_app.UNINSTALL_KEY, fatal=False)
    except Exception:  # noqa: BLE001
        add("卸载项", False, "HKCU\\" + register_app.UNINSTALL_KEY, fatal=False)

    local_ver = register_app._version(home)
    add("版本文件", local_ver != "0.0.0", local_ver, fatal=False)

    latest = None
    if net:
        try:
            if home not in sys.path:
                sys.path.insert(0, home)
            import model_fetch
            latest = model_fetch.fetch_manifest("AsterNEXT/AsterAI-NEXT-Me")
            add("在线清单", True, f"latest={latest.get('version')}", fatal=False)
            add("版本一致", str(latest.get("version")) == local_ver,
                f"本地 {local_ver} / 线上 {latest.get('version')}", fatal=False)
        except Exception as exc:  # noqa: BLE001
            add("在线清单", False, f"{exc}", fatal=False)

    fatal_bad = [i for i in items if i["fatal"] and not i["ok"]]
    return {"ok": not fatal_bad, "home": home, "version": local_ver,
            "latest": (latest or {}).get("version"), "items": items}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=os.environ.get("ASTER_HOME", r"D:\AsterAI"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-net", action="store_true")
    args = ap.parse_args()
    out = run(os.path.abspath(args.home), net=not args.no_net)
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for it in out["items"]:
            mark = "OK  " if it["ok"] else ("FAIL" if it["fatal"] else "warn")
            print(f"[{mark}] {it['name']}: {it['detail']}")
        print("结论：" + ("通过" if out["ok"] else "有致命项，需处理"))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
