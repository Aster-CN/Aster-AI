# -*- coding: utf-8 -*-
"""模型自助下载 MOD：让 Aster 自己去魔搭拉 gguf、装进 soul、重启引擎自检。

用法（在对话里说）：
    下载模型 AsterNEXT/AsterAI-NEXT-Me gguf/xxx.gguf
    下载进度
    取消下载
    装模型 xxx.gguf
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

MOD_NAME = "模型自助下载"
MOD_VERSION = "0.1.0"
MOD_DESC = "从魔搭下载 gguf，装进 soul 并重启引擎自检（公开仓库免 key）"

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import model_fetch  # noqa: E402

DEFAULT_DEST = r"D:\AsterAI\models"
_JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()
_CURRENT = {"id": ""}


def get_description() -> str:
    return MOD_DESC


def on_load() -> None:
    return None


def _soul_path() -> Path:
    home = os.environ.get("ASTER_HOME") or r"D:\AsterAI"
    return Path(home) / "aster_soul.json"


def _human(n: int) -> str:
    return f"{n / 1e9:.2f} GB" if n >= 1e9 else f"{n / 1e6:.0f} MB"


def _parse(text: str) -> dict:
    """从一句话里抠出 repo / file / dest。"""
    out = {"repo": "", "file": "", "dest": DEFAULT_DEST}
    for tok in text.replace("，", " ").replace(",", " ").split():
        if tok.startswith("http://") or tok.startswith("https://"):
            # https://www.modelscope.cn/models/OWNER/NAME
            parts = [p for p in tok.split("/") if p]
            idx = parts.index("models") + 1 if "models" in parts else 0
            if len(parts) >= idx + 2:
                out["repo"] = parts[idx] + "/" + parts[idx + 1]
        elif tok.count("/") == 1 and not tok.lower().endswith(".gguf") and not tok.startswith("D:"):
            out["repo"] = tok
        elif tok.lower().endswith(".gguf") or ("." in tok and "/" not in tok and not tok.startswith("D:")):
            out["file"] = tok
        elif tok.startswith("D:\\") or tok.startswith("D:/"):
            out["dest"] = tok
    return out


def _run(job_id: str) -> None:
    job = _JOBS[job_id]
    try:
        path = model_fetch.download(
            job["repo"], job["file"], job["dest"],
            progress=lambda d, t: job.update(done=d, total=t),
            should_cancel=lambda: job["cancel"],
        )
        job.update(status="done", path=str(path))
        _CURRENT["id"] = job_id
    except InterruptedError:
        job.update(status="cancelled")
    except Exception as exc:  # noqa: BLE001
        job.update(status="failed", error=str(exc))


def _start(args: dict) -> str:
    if not args["repo"] or not args["file"]:
        return "要告诉我仓库和文件名，例如：下载模型 AsterNEXT/AsterAI-NEXT-Me gguf/xxx.gguf"
    job_id = f"j{int(time.time() * 1000) % 100000}"
    _JOBS[job_id] = {"repo": args["repo"], "file": args["file"], "dest": args["dest"],
                     "status": "running", "done": 0, "total": 0, "cancel": False,
                     "path": "", "error": "", "started": time.time()}
    _CURRENT["id"] = job_id
    threading.Thread(target=_run, args=(job_id,), daemon=True).start()
    return f"开始下载 {args['repo']} / {args['file']} → {args['dest']}。说「下载进度」可查。"


def _progress() -> str:
    job = _JOBS.get(_CURRENT["id"])
    if not job:
        return "现在没有下载任务。"
    if job["status"] == "running":
        pct = job["done"] * 100 / job["total"] if job["total"] else 0
        speed = job["done"] / max(1e-6, time.time() - job["started"]) / 1e6
        return f"下载中 {pct:.1f}%（{_human(job['done'])} / {_human(job['total'])}，{speed:.1f} MB/s）"
    if job["status"] == "done":
        return f"下载完成：{job['path']}。说「装模型 {Path(job['path']).name}」即可切换引擎。"
    if job["status"] == "cancelled":
        return "下载已取消，`.part` 保留，可续传。"
    return f"下载失败：{job['error']}"


def _install(name: str) -> str:
    job = _JOBS.get(_CURRENT["id"]) or {}
    candidates = []
    if job.get("path") and (not name or Path(job["path"]).name == name):
        candidates.append(Path(job["path"]))
    dest = Path(job.get("dest") or DEFAULT_DEST)
    if dest.exists():
        candidates += sorted(dest.glob(name or "*.gguf"))
    if not candidates:
        return f"没找到模型文件 {name or ''}；先「下载模型」。"
    target = candidates[0]

    soul_path = _soul_path()
    if not soul_path.exists():
        return f"找不到 soul：{soul_path}"
    data = json.loads(soul_path.read_text(encoding="utf-8"))
    backup = soul_path.with_suffix(soul_path.suffix + f".backup-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copy2(soul_path, backup)
    data["model_path"] = str(target)
    soul_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    note = ""
    try:
        import agent_gui  # 只在真实运行时存在
        agent_gui.apply_brain_paths()
        agent_gui.stop_embedded()
        agent_gui.start_embedded(timeout=180)
        try:
            st = agent_gui.brain_status()
        except Exception:  # noqa: BLE001
            st = {}
        if isinstance(st, dict) and st.get("ok"):
            note = "；引擎已重启，自检通过"
        else:
            problems = (st or {}).get("problems") if isinstance(st, dict) else None
            note = "；soul 已写入，但引擎未就绪" + (f"（{'; '.join(problems)}）" if problems else "")
    except Exception as exc:  # noqa: BLE001
        note = f"；soul 已写入，但引擎未重启（{exc}），重启 Aster 生效"
    return f"已切换到 {target.name}{note}。备份：{backup.name}"


def handle_command(text: str) -> str | None:
    t = (text or "").strip()
    if not t:
        return None
    if "取消下载" in t and "模型" not in t:
        job = _JOBS.get(_CURRENT["id"])
        if job and job["status"] == "running":
            job["cancel"] = True
            return "收到，正在取消。"
        return "没有正在进行的下载。"
    if "下载进度" in t or ("进度" in t and "模型" in t):
        return _progress()
    if t.startswith("装模型") or t.startswith("安装模型"):
        name = t.replace("装模型", "").replace("安装模型", "").strip()
        return _install(name)
    if "下载模型" in t:
        with _LOCK:
            return _start(_parse(t))
    return None
