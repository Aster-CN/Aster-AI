# -*- coding: utf-8 -*-
"""aster_dev —— 给开发者/AI 用的无窗口调试驱动。

它做的事：把 agent_gui 的 AI_Agent 跑起来（不显示窗口），喂一条消息，
记录「哪个 MOD 接了手、钩子花了多久、注入了多少字、最终 Prompt 长什么样」，
然后打印成 JSON。模型默认被桩掉，所以调试 MOD 不烧 API 额度。

常用：

    # 单条消息，桩模型，打印事件
    python tools/aster_dev.py --msg "看看今天的新闻" --trace

    # 用真实模型（会调用你配置的后端）
    python tools/aster_dev.py --msg "看看今天的新闻" --real

    # 一批消息，输出 JSON
    python tools/aster_dev.py --batch cases.json --json

    # 用本地运行目录的配置和 MOD（只读用的临时副本请自行备份）
    python tools/aster_dev.py --home "D:\\AsterAI" --msg "北京天气"

    # 只检查 MOD 能否加载、钩子是否齐全
    python tools/aster_dev.py --check

退出码：0 正常，1 有断言失败（配合 --expect）。
"""

import argparse
import json
import os
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _early_home():
    """先扫一遍 --home：home 里自带 agent_gui.py 时，代码也用它（工作区验证优先）。"""
    argv = sys.argv[1:]
    for i, a in enumerate(argv):
        if a == "--home" and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith("--home="):
            return a.split("=", 1)[1]
    return None


_EARLY = _early_home()
if _EARLY:
    _h = os.path.abspath(_EARLY)
    if os.path.isfile(os.path.join(_h, "agent_gui.py")):
        sys.path.insert(0, _h)

import agent_gui as core  # noqa: E402

PATH_KEYS = ("SOUL_JSON", "MEMORY_JSON", "CLOUD_DB", "MODEFILE_PATH", "LOG_PATH",
             "TRAIN_JSONL", "MODS_DIR")


def redirect_home(home):
    """把运行期文件与 mods 目录指到指定 home（默认仓库根目录）。"""
    home = os.path.abspath(home)
    core.MODS_DIR = os.path.join(home, "mods")
    core.SOUL_JSON = os.path.join(home, "aster_soul.json")
    core.MEMORY_JSON = os.path.join(home, "aster_memory.json")
    core.CLOUD_DB = os.path.join(home, "aster_cloud.db")
    core.MODEFILE_PATH = os.path.join(home, "Modelfile.aster")
    logs = os.path.join(home, "logs")
    try:
        os.makedirs(logs, exist_ok=True)
    except OSError:
        logs = home
    core.LOG_PATH = os.path.join(logs, "agent.log")
    core.TRAIN_JSONL = os.path.join(home, "training_data.jsonl")
    return home


CLONE_FILES = ("aster_soul.json", "aster_memory.json", "aster_cloud.db",
               ".legacy_seen.json")


def clone_home(src, dest):
    """把真实运行目录复制一份来调试：soul / 记忆 / 数据库 / mods，不动原件。"""
    import shutil
    import tempfile
    src = os.path.abspath(src)
    dest = dest or tempfile.mkdtemp(prefix="aster_dev_")
    os.makedirs(dest, exist_ok=True)
    for name in CLONE_FILES:
        f = os.path.join(src, name)
        if os.path.isfile(f):
            shutil.copy2(f, os.path.join(dest, name))
    src_mods = os.path.join(src, "mods")
    if os.path.isdir(src_mods):
        shutil.copytree(src_mods, os.path.join(dest, "mods"),
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
                        dirs_exist_ok=True)
        for marker in (".legacy_seen.json",):
            if os.path.isfile(os.path.join(src_mods, marker)):
                shutil.copy2(os.path.join(src_mods, marker), os.path.join(dest, "mods", marker))
    return dest


def config_snapshot(app):
    ext = app.soul.get("backends", {}).get(app.soul.get("active_backend", "cloud"), {})
    return {
        "backend": app.soul.get("active_backend"),
        "model": ext.get("model") or "(未配置)",
        "key_set": bool(ext.get("api_key")),
        "auto_fallback": app.soul.get("auto_fallback"),
        "local_ready": app.soul.get("local_ready"),
        "mods_enabled": app.mods.enabled_ids(),
        "mods_loaded": list(app.mods.records),
        "knowledge": len(app.memory.get("knowledge_db", [])),
        "recent": len(app.memory.get("recent_dialogs", [])),
        "persona_chars": len(app.memory.get("persona", "")),
        "system_prompt_chars": len(app._persona()),
    }


def build_app(hide=True):
    import tkinter as tk
    core._enable_dpi()
    root = tk.Tk()
    if hide:
        root.withdraw()
    app = core.AI_Agent(root)
    pump(root, 12)
    return root, app


def pump(root, times=10, delay=0.05):
    for _ in range(times):
        root.update()
        time.sleep(delay)


def wait_idle(root, app, timeout=180):
    deadline = time.time() + timeout
    while app.is_processing and time.time() < deadline:
        pump(root, 2, 0.05)
    return not app.is_processing


def instrument(app, events):
    """给 MOD 调度与模型调用包一层，记录耗时与结果。"""
    mgr = app.mods

    orig_run_hook = mgr.run_hook
    def run_hook(hook, **kwargs):
        t0 = time.perf_counter()
        out = orig_run_hook(hook, **kwargs)
        ms = int((time.perf_counter() - t0) * 1000)
        for mid, res in out:
            events.append({"kind": "hook", "mod": mid, "hook": hook, "ms": ms,
                           "chars": len(str((res or {}).get("context") or (res or {}).get("reply") or "")),
                           "error": (res or {}).get("error") if isinstance(res, dict) else None,
                           "note": (res or {}).get("note") if isinstance(res, dict) else None})
        if not out:
            events.append({"kind": "hook", "mod": "-", "hook": hook, "ms": ms, "empty": True})
        return out
    mgr.run_hook = run_hook

    orig_early = mgr.try_early_reply
    def try_early_reply(text):
        t0 = time.perf_counter()
        out = orig_early(text)
        ms = int((time.perf_counter() - t0) * 1000)
        events.append({"kind": "early_reply", "mod": out[0] if out else "-", "ms": ms,
                       "chars": len(out[1]) if out else 0})
        return out
    mgr.try_early_reply = try_early_reply

    orig_chat = app._do_chat
    def do_chat(prompt, system=None, memory=""):
        t0 = time.perf_counter()
        ans, used = orig_chat(prompt, system, memory=memory)
        events.append({"kind": "model", "backend": used, "ms": int((time.perf_counter() - t0) * 1000),
                       "prompt_chars": len(prompt), "answer_chars": len(ans)})
        app._last_prompt = prompt
        app._last_system = system or ""
        return ans, used

    app._do_chat = do_chat
    app._orig_do_chat = orig_chat


def stub_model(app, events):
    def fake(prompt, system=None, memory=""):
        app._last_prompt = prompt
        app._last_system = system or ""
        has_block = "外部资料:" in prompt
        events.append({"kind": "model", "backend": "stub", "ms": 0,
                       "prompt_chars": len(prompt), "injected": has_block})
        return ("【桩】收到 %d 字 Prompt，外部资料=%s" % (len(prompt), "有" if has_block else "无"), "stub")
    app._do_chat = fake


def send(root, app, text, timeout=180):
    t0 = time.perf_counter()
    app.log("您", text)
    app.is_processing = True
    app._input_state(False)
    import threading
    threading.Thread(target=app.process, args=(text,), daemon=True).start()
    ok = wait_idle(root, app, timeout)
    return ok, int((time.perf_counter() - t0) * 1000)


def chat_text(app):
    try:
        return app.chat.get("1.0", "end-1c")
    except Exception:
        return ""


def last_reply(app, start=0):
    """只从本轮新追加的对话区文本里取 AI/MOD 回复。"""
    text = chat_text(app)[start:]
    marker = None
    for tag in ("\nAI", "\nMOD/", "\nAster"):
        idx = text.rfind(tag)
        if idx >= 0 and (marker is None or idx > marker):
            marker = idx
    if marker is None:
        return ""
    block = text[marker:].strip().splitlines()
    if len(block) < 2:
        return ""
    return "\n".join(block[1:]).strip()


def run_case(root, app, text, model="stub", trace=False):
    events = []
    if model == "stub":
        stub_model(app, events)
    else:
        app._do_chat = app._orig_do_chat
        instrument_chat = app._do_chat
        def wrapped(prompt, system=None, memory=""):
            t0 = time.perf_counter()
            ans, used = instrument_chat(prompt, system, memory=memory)
            events.append({"kind": "model", "backend": used,
                           "ms": int((time.perf_counter() - t0) * 1000),
                           "prompt_chars": len(prompt), "answer_chars": len(ans)})
            app._last_prompt = prompt
            app._last_system = system or ""
            return ans, used
        app._do_chat = wrapped
    before = len(chat_text(app))
    prev_ai = getattr(app, "_last_ai", None)
    ok, total_ms = send(root, app, text)
    pump(root, 3, 0.02)
    # 对话区超过 800 行会被截断，按文本切片的偏移就失效了；优先用应用记下的最后一句
    fresh = getattr(app, "_last_ai", None)
    if fresh and fresh != prev_ai:
        reply = str(fresh).strip()
    else:
        reply = last_reply(app, before)
    return {
        "text": text,
        "ok": ok,
        "total_ms": total_ms,
        "reply": reply,
        "reply_chars": len(reply),
        "events": events,
        "prompt_chars": len(getattr(app, "_last_prompt", "") or ""),
        "injected": "外部资料:" in (getattr(app, "_last_prompt", "") or ""),
        "system_has_guard": "外部资料" in (getattr(app, "_last_system", "") or ""),
    }


def main():
    ap = argparse.ArgumentParser(description="Aster 无窗口调试驱动")
    ap.add_argument("--msg", action="append", default=[], help="要发的消息，可重复")
    ap.add_argument("--batch", help="JSON 文件：[\"msg1\", \"msg2\"] 或 {\"cases\": [...]}")
    ap.add_argument("--home", default=ROOT, help="运行目录（soul/memory/db/mods 都在这里取）")
    ap.add_argument("--clone-home", default="", metavar="SRC",
                    help="克隆这个运行目录再调试（不动原件，适合接本地正式实例）")
    ap.add_argument("--real", action="store_true", help="用真实模型（会调用后端）")
    ap.add_argument("--trace", action="store_true", help="打印事件明细")
    ap.add_argument("--json", action="store_true", help="只输出 JSON")
    ap.add_argument("--json-out", default="", metavar="PATH",
                    help="把测试结果按 UTF-8 直接写入文件（避免 shell 重定向改坏中文）")
    ap.add_argument("--check", action="store_true", help="只做 MOD 加载与兼容自检")
    ap.add_argument("--enable", default="", help="先启用这些 MOD（逗号分隔）")
    ap.add_argument("--disable", default="", help="先停用这些 MOD（逗号分隔）")
    ap.add_argument("--dump-prompt", default="", metavar="PATH",
                    help="把最后一次的 Prompt 与 system 写到文件，便于逐字检查")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args()

    if args.clone_home:
        home = redirect_home(clone_home(args.clone_home, os.path.join(ROOT, ".devhome")))
        print(f"# 已克隆 {args.clone_home} → {home}", file=sys.stderr)
    else:
        home = redirect_home(args.home)
    root, app = build_app(hide=True)
    instrument(app, [])
    model = "real" if args.real else "stub"

    for mid in [m.strip() for m in args.enable.split(",") if m.strip()]:
        ok, err = app.mods.enable(mid)
        if not ok:
            print(f"!! 启用 {mid} 失败：{err}", file=sys.stderr)
    for mid in [m.strip() for m in args.disable.split(",") if m.strip()]:
        app.mods.disable(mid)
    if args.enable or args.disable:
        pump(root, 4)

    if args.check:
        rows = app.mods.check_compat()
        loaded, failed = app.mods.reload_all()
        out = {"home": home, "config": config_snapshot(app),
               "loaded": loaded, "failed": failed, "mods": rows}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        root.destroy()
        return 0 if not failed and all(r["ok"] for r in rows) else 1

    cases = list(args.msg)
    if args.batch:
        data = json.load(open(args.batch, encoding="utf-8-sig"))   # Windows 记事本/PowerShell 会带 BOM
        cases += data["cases"] if isinstance(data, dict) else data
    if not cases:
        ap.error("至少给一条 --msg 或 --batch")

    results = []
    for text in cases:
        try:
            results.append(run_case(root, app, text, model, args.trace))
        except Exception:
            results.append({"text": text, "ok": False, "exception": traceback.format_exc()[-500:]})
        if args.trace and not args.json:
            print(f"\n=== {text} ===")
            for ev in results[-1].get("events", []):
                print("  ", json.dumps(ev, ensure_ascii=False))
            print("   reply:", (results[-1].get("reply") or "")[:200].replace("\n", " "))

    if args.dump_prompt:
        with open(args.dump_prompt, "w", encoding="utf-8") as f:
            f.write("=== SYSTEM ===\n")
            f.write(getattr(app, "_last_system", "") or "")
            f.write("\n\n=== PROMPT ===\n")
            f.write(getattr(app, "_last_prompt", "") or "")
        print(f"# prompt 已写入 {args.dump_prompt}", file=sys.stderr)

    payload = {"home": home, "model": model, "results": results}
    if args.json_out:
        # 走 shell 重定向会被控制台编码截胡（中文变成 U+FFFD），要什么编码自己写
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print(f"# 结果已写入 {args.json_out}", file=sys.stderr)
    if args.json or not args.trace:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    root.destroy()
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
