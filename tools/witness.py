#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""witness —— 翻阅 DSH 会话记录的小工具。

它只读不写（除 --export 时写你自己指定的文件），把 DSH 存在
``~/.dsh/sessions/<项目>/<会话>/session.v4.jsonl.zstd`` 里的对话记录
解出来，按人读的样子打印或导出成 Markdown。

用法：
    python tools/witness.py --list
    python tools/witness.py --show 9b546c7f --tail 40
    python tools/witness.py --show 9b546c7f --grep 图标
    python tools/witness.py --export 9b546c7f --out docs/history/x.md
    python tools/witness.py --export-all --out docs/history

依赖：优先用 Python 的 ``zstandard`` 模块；没有就调用 zstd.exe
（默认找 ``D:\\Dev\\C-MSYS\\ucrt64\\bin\\zstd.exe``，可用 --zstd 指定）。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime

SESSIONS_ROOT = os.path.join(os.path.expanduser("~"), ".dsh", "sessions")
ZSTD_CANDIDATES = (
    r"D:\Dev\C-MSYS\ucrt64\bin\zstd.exe",
    r"C:\Program Files\Git\usr\bin\zstd.exe",
    "zstd",
)

_SKIP_PREFIX = ("[Compressed conversation section]",)
_TIME_SAMPLE = "Time sampled while preparing"


def _utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def decode_project(name: str) -> str:
    """把 ``--D-~65B0~5EFA~6587~4EF6~5939-office--`` 还原成 D:\\新建文件夹\\office。"""
    body = name
    if body.startswith("--") and body.endswith("--"):
        body = body[2:-2]

    def _esc(m):
        try:
            return chr(int(m.group(1), 16))
        except ValueError:
            return m.group(0)

    body = re.sub(r"~([0-9A-Fa-f]{4})", _esc, body)
    parts = body.split("-")
    if len(parts) >= 2 and len(parts[0]) == 1 and parts[0].isalpha():
        drive, rest = parts[0], parts[1:]
    else:
        drive, rest = "", parts
    if not drive:
        return body.replace("-", os.sep)
    guess = (drive + ":" + os.sep + os.sep.join(rest)).rstrip(os.sep)
    return _repair_join(guess)


def _repair_join(path: str) -> str:
    """编码把目录名里的 ``-`` 和路径分隔符混在一起；用存在性把 ``-`` 拼回名字里。"""
    if os.path.exists(path) or len(path) < 3 or path[1] != ":":
        return path
    drive, remainder = path[0] + ":", path[2:]
    parts = [p for p in remainder.split(os.sep) if p]
    acc = drive + os.sep
    index = 0
    while index < len(parts):
        candidate = os.path.join(acc, parts[index])
        if os.path.exists(candidate):
            acc, index = candidate, index + 1
            continue
        if index + 1 < len(parts):
            joined = os.path.join(acc, parts[index] + "-" + parts[index + 1])
            if os.path.exists(joined):
                acc, index = joined, index + 2
                continue
        acc, index = candidate, index + 1
    return acc.rstrip(os.sep)


def find_zstd(explicit: str | None = None):
    if explicit:
        return explicit
    for cand in ZSTD_CANDIDATES:
        path = shutil.which(cand) if not os.path.isabs(cand) else (cand if os.path.exists(cand) else None)
        if path:
            return path
    return None


def _maybe_zstd_module():
    try:
        import zstandard  # type: ignore

        return zstandard
    except Exception:
        return None


def read_bytes(path: str, zstd_exe: str | None):
    """读 .jsonl 或 .jsonl.zstd，返回未压缩的 bytes。"""
    if not path.endswith(".zstd"):
        with open(path, "rb") as f:
            return f.read()
    mod = _maybe_zstd_module()
    if mod is not None:
        with open(path, "rb") as f:
            return mod.ZstdDecompressor().stream_reader(f).read()
    exe = find_zstd(zstd_exe)
    if not exe:
        raise SystemExit("找不到 zstd：请 pip install zstandard，或用 --zstd 指定 zstd.exe 路径")
    proc = subprocess.run([exe, "-d", "-c", path], capture_output=True)
    if proc.returncode != 0:
        raise SystemExit("zstd 解压失败：" + proc.stderr.decode("utf-8", "replace")[:400])
    return proc.stdout


def sessions() -> list[dict]:
    found = []
    if not os.path.isdir(SESSIONS_ROOT):
        return found
    for project in sorted(os.listdir(SESSIONS_ROOT)):
        pdir = os.path.join(SESSIONS_ROOT, project)
        if not os.path.isdir(pdir):
            continue
        for sid in sorted(os.listdir(pdir)):
            sdir = os.path.join(pdir, sid)
            if not os.path.isdir(sdir):
                continue
            path = os.path.join(sdir, "session.v4.jsonl.zstd")
            if not os.path.exists(path):
                path = os.path.join(sdir, "session.v4.jsonl")
            if not os.path.exists(path):
                continue
            st = os.stat(path)
            found.append(
                {
                    "project": decode_project(project),
                    "project_raw": project,
                    "sid": sid.replace("session-", ""),
                    "path": path,
                    "mtime": st.st_mtime,
                    "size": st.st_size,
                }
            )
    found.sort(key=lambda d: d["mtime"], reverse=True)
    return found


def load(path: str, zstd_exe: str | None = None) -> list[dict]:
    raw = read_bytes(path, zstd_exe)
    records = []
    for line in raw.decode("utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def text_of(rec: dict) -> str:
    data = rec.get("data") or {}
    texts = []
    for holder in (data.get("message"), data):
        if not isinstance(holder, dict):
            continue
        content = holder.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    texts.append(str(part.get("text") or ""))
                elif isinstance(part, str):
                    texts.append(part)
        elif isinstance(holder.get("text"), str):
            texts.append(holder["text"])
        if texts:
            break
    return "\n".join(t for t in texts if t).strip()


def is_noise(text: str) -> bool:
    if not text:
        return True
    if any(text.startswith(p) for p in _SKIP_PREFIX):
        return True
    if text.startswith("<system-reminder>"):
        return True
    if _TIME_SAMPLE in text:
        return True
    if text.startswith("[Compressed conversation section]"):
        return True
    return False


def turns(records: list[dict]) -> list[dict]:
    """抽出「人说的话」和「AI 说的话」，按时间排序。"""
    out = []
    for rec in records:
        kind = rec.get("type")
        if kind not in ("user/message", "assistant/message"):
            continue
        text = text_of(rec)
        if kind == "user/message" and is_noise(text):
            continue
        if not text:
            continue
        role = "人" if kind == "user/message" else "Aster"
        out.append({"time": rec.get("time"), "role": role, "text": text, "kind": kind})
    return out


def count_calls(records: list[dict]) -> dict:
    stats = {"tool": 0, "assistant": 0, "user": 0, "turn": 0}
    for rec in records:
        kind = rec.get("type") or ""
        if kind == "tool/call":
            stats["tool"] += 1
        elif kind == "assistant/message":
            stats["assistant"] += 1
        elif kind == "user/message":
            stats["user"] += 1
        elif kind == "turn/start":
            stats["turn"] += 1
    return stats


def fmt_time(ms) -> str:
    if not isinstance(ms, (int, float)):
        return ""
    try:
        return datetime.fromtimestamp(ms / 1000).strftime("%m-%d %H:%M")
    except (OSError, OverflowError, ValueError):
        return ""


def clip(text: str, limit: int) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if limit and len(text) > limit:
        return text[:limit].rstrip() + " …"
    return text


def render(records: list[dict], limit: int = 0, keep_noise: bool = False) -> str:
    lines = []
    for turn in turns(records):
        body = clip(turn["text"], limit) if not keep_noise else turn["text"]
        stamp = fmt_time(turn["time"])
        head = f"**{turn['role']}**" + (f" · {stamp}" if stamp else "")
        lines.append(head)
        lines.append(body)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def find_session(key: str) -> dict:
    items = sessions()
    exact = [s for s in items if s["sid"] == key or s["sid"].startswith(key)]
    if not exact:
        raise SystemExit(f"没找到会话 {key!r}，用 --list 看现有会话")
    if len(exact) > 1:
        exact.sort(key=lambda d: d["mtime"], reverse=True)
    return exact[0]


def cmd_list(args) -> None:
    items = sessions()
    if not items:
        print(f"没有找到会话目录：{SESSIONS_ROOT}")
        return
    print(f"DSH 会话目录：{SESSIONS_ROOT}\n")
    print(f"{'时间':<12} {'大小':>10}   {'会话':<10} 项目")
    for s in items:
        when = datetime.fromtimestamp(s["mtime"]).strftime("%m-%d %H:%M")
        print(f"{when:<12} {s['size'] / 1e6:>9.1f}M   {s['sid'][:8]:<10} {s['project']}")


def cmd_show(args) -> None:
    s = find_session(args.show)
    recs = load(s["path"], args.zstd)
    stats = count_calls(recs)
    ts = turns(recs)
    print(f"# 会话 {s['sid']}")
    print(f"项目：{s['project']}")
    print(f"用户 {stats['user']} 条 / 助手 {stats['assistant']} 条 / 工具调用 {stats['tool']} 次 / 轮次 {stats['turn']}")
    print()
    shown = ts[-args.tail :] if args.tail else ts
    if args.grep:
        needle = args.grep.lower()
        shown = [t for t in shown if needle in t["text"].lower()]
        print(f"（匹配 {len(shown)} 条）\n")
    for turn in shown:
        stamp = fmt_time(turn["time"])
        print(f"[{stamp}] {turn['role']}：")
        print(clip(turn["text"], args.limit))
        print()


def _export_markdown(s: dict, recs: list[dict], limit: int) -> str:
    stats = count_calls(recs)
    ts = turns(recs)
    start = fmt_time(ts[0]["time"]) if ts else ""
    lines = [
        f"# 对话记录 · {s['sid'][:8]}",
        "",
        f"- 项目目录：`{s['project']}`",
        f"- 开始：{start or '未知'}",
        f"- 规模：人 {stats['user']} 条、Aster {stats['assistant']} 条、工具调用 {stats['tool']} 次、轮次 {stats['turn']}",
        f"- 原文：`{s['path']}`",
        f"- 完整翻阅：`python tools/witness.py --show {s['sid'][:8]}`",
        "",
        "---",
        "",
    ]
    lines.append(render(recs, limit=limit))
    return "\n".join(lines)


def cmd_export(args) -> None:
    s = find_session(args.export)
    recs = load(s["path"], args.zstd)
    out = args.out or os.path.join("docs", "history", f"{s['sid'][:8]}.md")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(_export_markdown(s, recs, args.limit))
    print(f"已写出 {out}（{os.path.getsize(out):,} 字节）")


def cmd_export_all(args) -> None:
    outdir = args.out or os.path.join("docs", "history")
    os.makedirs(outdir, exist_ok=True)
    items = sessions()
    made = []
    for s in items:
        target = os.path.join(outdir, f"{s['sid'][:8]}.md")
        if os.path.exists(target) and not args.force:
            continue
        recs = load(s["path"], args.zstd)
        with open(target, "w", encoding="utf-8", newline="\n") as f:
            f.write(_export_markdown(s, recs, args.limit))
        made.append((s, target, len(recs)))
    index = os.path.join(outdir, "INDEX.md")
    rows = ["# 会话索引", "", f"由 `tools/witness.py` 生成于 {datetime.now():%Y-%m-%d %H:%M}。", "",
            "| 时间 | 会话 | 项目 | 规模 |", "| --- | --- | --- | --- |"]
    for s in items:
        when = datetime.fromtimestamp(s["mtime"]).strftime("%Y-%m-%d %H:%M")
        rows.append(f"| {when} | `{s['sid'][:8]}` | `{s['project']}` | {s['size'] / 1e6:.1f} MB |")
    with open(index, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(rows) + "\n")
    print(f"已写出索引 {index}；本次新导出 {len(made)} 个会话到 {outdir}")


def main(argv=None) -> int:
    _utf8_stdout()
    ap = argparse.ArgumentParser(description="翻阅 DSH 会话记录")
    ap.add_argument("--list", action="store_true", help="列出所有会话")
    ap.add_argument("--show", metavar="会话ID前缀", help="打印某个会话的对话")
    ap.add_argument("--export", metavar="会话ID前缀", help="把某个会话导出成 Markdown")
    ap.add_argument("--export-all", action="store_true", help="把所有会话导出到 --out 目录")
    ap.add_argument("--out", help="导出路径（文件或目录）")
    ap.add_argument("--tail", type=int, default=0, help="只看最后 N 条")
    ap.add_argument("--limit", type=int, default=0, help="每条消息最多保留字符数（0=全文）")
    ap.add_argument("--grep", help="只看包含关键词的消息")
    ap.add_argument("--force", action="store_true", help="--export-all 时覆盖已存在的文件")
    ap.add_argument("--zstd", help="zstd.exe 路径")
    args = ap.parse_args(argv)

    if args.list:
        cmd_list(args)
        return 0
    if args.show:
        cmd_show(args)
        return 0
    if args.export:
        cmd_export(args)
        return 0
    if args.export_all:
        cmd_export_all(args)
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
