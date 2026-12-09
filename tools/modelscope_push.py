#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""魔搭（ModelScope）上传器：只用 API + git-lfs，不依赖网页。

认证流程（2026-12 实测）：
    POST /api/v1/login  {"AccessToken": "<ms-...>"}  → Data.AccessToken（会话令牌）
    之后所有请求带 Authorization: Bearer <会话令牌>

用法：
    set MS_TOKEN=ms-xxxx
    python -B tools\\modelscope_push.py --check
    python -B tools\\modelscope_push.py --repo AsterAI-NEXT-Me --create
    python -B tools\\modelscope_push.py --repo AsterAI-NEXT-Me --files a.gguf b.zip
    python -B tools\\modelscope_push.py --repo AsterAI-NEXT-Me --files a.gguf --only-git
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.modelscope.cn"
API = f"{BASE}/api/v1"
HOST = "www.modelscope.cn"
DEFAULT_FILES = [
    Path(r"D:\AsterAI\models\aster-3b-v6.q4_K_M.gguf"),
    ROOT / "dist" / "release" / "engine-cuda13.zip",
    ROOT / "dist" / "release" / "AsterAI-v1.0.7-src.7z",
    ROOT / "dist" / "release" / "checksums.sha256",
    ROOT / "docs" / "models" / "模型卡.md",
]


class MS:
    def __init__(self, token: str):
        self.token = token
        self.access = ""

    def _req(self, path: str, method: str = "GET", payload=None, auth: bool = True) -> dict:
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(f"{API}{path}", data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if auth and self.access:
            req.add_header("Authorization", f"Bearer {self.access}")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            raise SystemExit(f"HTTP {e.code} {method} {path}: {body[:400]}")
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            raise SystemExit(f"非 JSON 响应 {path}: {body[:200]}")


def login(ms: MS) -> dict:
    r = ms._req("/login", "POST", {"AccessToken": ms.token}, auth=False)
    if not r.get("Success"):
        raise SystemExit(f"登录失败：{r}")
    ms.access = r["Data"]["AccessToken"]
    return r["Data"]


def run(cmd: list[str], cwd: Path | None = None, quiet: bool = False) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"命令失败（{r.returncode}）：{' '.join(cmd)}\n{r.stdout[-600:]}\n{r.stderr[-600:]}")
    if not quiet:
        tail = (r.stdout or r.stderr or "").strip().splitlines()[-1:] or [""]
        print("   ", tail[0][:160])
    return r


def ensure_repo(ms: MS, name: str, username: str, license_: str = "Apache-2.0") -> str:
    payload = {
        "Name": name,
        "License": license_,
        "Visibility": 1,
        "Description": "AsterAI NEXT Me：陪伴型智能体的本地权重与引擎（自有语料、自研 SFT、非蒸馏）",
        "ModelType": "text-generation",
    }
    try:
        r = ms._req("/models", "POST", payload)
        print(f"建仓返回：{json.dumps(r, ensure_ascii=False)[:220]}")
    except SystemExit as e:
        if "exist" not in str(e).lower() and "409" not in str(e):
            print(f"建仓提示：{str(e)[:200]}")
    return f"{username}/{name}"


def push(ms: MS, repo_id: str, files: list[Path], username: str) -> None:
    files = [f for f in files if f.exists()]
    missing = [str(f) for f in DEFAULT_FILES if not f.exists()]
    if not files:
        raise SystemExit("没有可上传的文件")
    for f in files:
        print(f"  · {f.name}  {f.stat().st_size / 1e9:.2f} GB")

    work = Path(tempfile.mkdtemp(prefix="ms-push-"))
    try:
        url = f"https://{username}:{ms.access}@{HOST}/{repo_id}.git"
        print(f"克隆 {repo_id} …")
        run(["git", "clone", "--depth", "1", url, str(work / "repo")], quiet=True)
        repo = work / "repo"
        run(["git", "lfs", "install", "--local"], cwd=repo, quiet=True)
        for f in files:
            ext = f.suffix.lower()
            pattern = f"*{ext}" if ext else f.name
            run(["git", "lfs", "track", pattern], cwd=repo, quiet=True)
        for f in files:
            print(f"复制 {f.name} …")
            shutil.copy2(f, repo / f.name)
        run(["git", "add", "-A"], cwd=repo, quiet=True)
        run(["git", "-c", "user.name=Aster", "-c", "user.email=3846300706@qq.com",
             "commit", "-m", "release: NEXT Me beta 0.3 —— 权重/引擎/源码/模型卡"], cwd=repo, quiet=True)
        print("推送（LFS 大文件，可能要几分钟）…")
        r = subprocess.run(["git", "push", "origin", "HEAD:master"], cwd=str(repo),
                           capture_output=True, text=True)
        if r.returncode != 0:
            print("master 推送失败，试 main：", (r.stderr or "")[-300:])
            run(["git", "push", "origin", "HEAD:main"], cwd=repo, quiet=True)
        print(f"完成：{BASE}/models/{repo_id}")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--repo", default="AsterAI-NEXT-Me")
    ap.add_argument("--create", action="store_true")
    ap.add_argument("--files", nargs="*")
    args = ap.parse_args()

    tok = os.environ.get("MS_TOKEN", "").strip()
    if not tok:
        raise SystemExit("缺少 MS_TOKEN 环境变量（魔搭访问令牌）")

    ms = MS(tok)
    info = login(ms)
    username = info.get("Username", "")
    print(f"登录成功：{username}  {info.get('Email', '')}")

    if args.check:
        return 0

    repo_id = f"{username}/{args.repo}"
    if args.create:
        repo_id = ensure_repo(ms, args.repo, username)

    files = [Path(p) for p in args.files] if args.files else DEFAULT_FILES
    push(ms, repo_id, files, username)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
