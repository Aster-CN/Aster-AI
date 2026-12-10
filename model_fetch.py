#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""模型自助下载：从魔搭（ModelScope）直接拉 gguf，免去用户两头跑。

设计要点：
- 只认白名单里的魔搭域名（配合 kb_whitelist 的 A 级直通）；
- 支持断点续传（Range）、sha256 校验、磁盘空间预检、取消；
- 公开仓库**不需要任何 key**（匿名下载）；私有仓库才需要只读 token。

用法：
    python -B model_fetch.py --repo AsterNEXT/AsterAI-NEXT-Me --file gguf/xxx.gguf --dest D:\\AsterAI\\models
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

MODELSCOPE_HOST = "www.modelscope.cn"
CHUNK = 1 << 20
TIMEOUT = 60
MAX_RETRIES = 3

Progress = Callable[[int, int], None]


def build_url(repo_id: str, file_path: str, revision: str = "master") -> str:
    """拼魔搭公开下载地址（匿名可用）。"""
    repo = urllib.parse.quote(repo_id.strip().strip("/"), safe="/")
    fp = urllib.parse.quote(file_path.strip().lstrip("/"), safe="/")
    rev = urllib.parse.quote(revision or "master", safe="")
    return f"https://{MODELSCOPE_HOST}/api/v1/models/{repo}/repo?Revision={rev}&FilePath={fp}"


def check_space(dest: Path, need: int, factor: float = 2.0) -> None:
    """下载前看一眼磁盘，至少留 factor 倍余量。"""
    free = shutil.disk_usage(dest if dest.exists() else dest.parent).free
    if free < need * factor:
        raise OSError(f"磁盘不足：需要约 {need * factor / 1e9:.1f} GB，剩余 {free / 1e9:.1f} GB")


def _open(url: str, offset: int = 0):
    headers = {"User-Agent": "AsterAI/1.0"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=TIMEOUT)


def download(repo_id: str, file_path: str, dest_dir: str | Path, *,
             expected_sha256: str = "", revision: str = "master",
             progress: Progress | None = None,
             should_cancel: Callable[[], bool] | None = None) -> Path:
    """下载单个文件；返回落地路径。中途失败会保留 .part 供续传。"""
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    name = Path(file_path).name
    final = dest / name
    part = dest / (name + ".part")
    url = build_url(repo_id, file_path, revision)

    # 先探一次大小（HEAD 常被拒，用 GET + Range: bytes=0-0）
    try:
        with _open(url, 0) as resp:
            total = int(resp.headers.get("Content-Length") or 0)
    except urllib.error.HTTPError as exc:
        raise OSError(f"模型不存在或无权限（HTTP {exc.code}）：{repo_id}/{file_path}") from exc
    if total <= 0:
        raise OSError("服务端没有返回文件大小，无法续传下载")
    check_space(dest, total)

    done = part.stat().st_size if part.exists() else 0
    if final.exists() and final.stat().st_size == total:
        return final

    for attempt in range(MAX_RETRIES):
        try:
            with _open(url, done) as resp:
                mode = "ab" if done else "wb"
                with open(part, mode) as fh:
                    while True:
                        if should_cancel and should_cancel():
                            raise InterruptedError("用户取消")
                        chunk = resp.read(CHUNK)
                        if not chunk:
                            break
                        fh.write(chunk)
                        done += len(chunk)
                        if progress:
                            progress(done, total)
            break
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if attempt == MAX_RETRIES - 1:
                raise
            time.sleep(2 * (attempt + 1))

    if done != total:
        raise OSError(f"下载不完整：{done}/{total}，保留 {part.name} 可续传")

    if expected_sha256:
        actual = sha256_of(part)
        if actual.lower() != expected_sha256.lower():
            raise OSError(f"校验失败：期望 {expected_sha256[:16]}…，实际 {actual[:16]}…")
    os.replace(part, final)
    return final


def fetch_manifest(repo_id: str, file: str = "latest.json", revision: str = "master") -> dict:
    """读仓库根的 latest.json（默认最新版清单）。"""
    url = build_url(repo_id, file, revision)
    try:
        with _open(url, 0) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as exc:
        raise OSError(f"没有找到 {file}（HTTP {exc.code}）") from exc
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise OSError(f"{file} 不是合法 JSON") from exc
    if not isinstance(data, dict) or not data.get("gguf"):
        raise OSError(f"{file} 缺少 gguf 字段")
    return data


def sha256_of(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def _print_progress(done: int, total: int) -> None:
    pct = done * 100 / total if total else 0
    mb = done / 1024 / 1024
    sys.stdout.write(f"\r  {pct:5.1f}%  {mb:8.1f} MB")
    sys.stdout.flush()


def main() -> int:
    ap = argparse.ArgumentParser(description="从魔搭下载 gguf 模型")
    ap.add_argument("--repo", required=True, help="如 AsterNEXT/AsterAI-NEXT-Me")
    ap.add_argument("--file", required=True, help="仓库内路径，如 gguf/xxx.gguf")
    ap.add_argument("--dest", required=True, help="落地目录")
    ap.add_argument("--sha256", default="", help="可选：期望的 sha256")
    ap.add_argument("--revision", default="master")
    args = ap.parse_args()

    try:
        out = download(args.repo, args.file, args.dest,
                       expected_sha256=args.sha256, revision=args.revision,
                       progress=_print_progress)
    except OSError as exc:
        print(f"\n[失败] {exc}")
        return 1
    print(f"\n[完成] {out}  {out.stat().st_size / 1e9:.2f} GB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
