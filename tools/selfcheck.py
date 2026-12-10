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


def _cpu_report():
    """CPU 型号 / 线程数 / AVX2。AVX2 用 IsProcessorFeaturePresent(40) 判断。"""
    name = ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            name = str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
    except Exception:  # noqa: BLE001
        pass
    avx2 = None
    try:
        import ctypes
        avx2 = bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(40))
    except Exception:  # noqa: BLE001
        pass
    return name, os.cpu_count() or 0, avx2


def _backend(engine):
    """返回 (backend, 说明)；backend 为 cuda 或 cpu。"""
    need = ("ggml-cuda.dll", "cudart64_13.dll", "cublas64_13.dll")
    if not engine or not all(os.path.exists(os.path.join(engine, n)) for n in need):
        return "cpu", "引擎未带 GPU 运行库 → 自动用 CPU（功能可用，速度慢）"
    try:
        import subprocess
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=8).stdout
        mb = max([int(x.strip()) for x in out.splitlines() if x.strip().isdigit()] or [0])
    except Exception:  # noqa: BLE001
        mb = 0
    if mb > 0:
        return "cuda", f"CUDA（显存 {mb} MB）"
    return "cpu", "未检测到 NVIDIA 显卡 → 自动用 CPU（功能可用，速度慢）"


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

    cpu_name, cpu_threads, avx2 = _cpu_report()
    cpu_ok = avx2 is not False
    detail = f"{cpu_name or '未知型号'} · {cpu_threads} 线程 · AVX2={'有' if avx2 else ('无' if avx2 is False else '未知')}"
    if not cpu_ok:
        detail += "；低于最低要求（建议 Intel 12 代及以上 / 支持 AVX2 的 AMD）"
    add("CPU 能力", cpu_ok, detail, fatal=False)

    backend, why = _backend(engine)
    add("运行后端", backend == "cuda", why, fatal=False)

    agent_mode = str((soul if isinstance(soul, dict) else {}).get("agent_mode") or "locked").lower()
    add("Agent 模式", agent_mode == "locked",
        "锁定（研发中，不装配 MOD Agent）" if agent_mode == "locked" else f"开启（{agent_mode}）",
        fatal=False)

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
