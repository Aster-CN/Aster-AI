#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 AsterAI 权重推到魔搭（ModelScope），全程走命令行 + git-lfs，不依赖网页。

为什么不用网页：用户反馈魔搭页面经常白屏。这里只用 API + git 协议。

准备：
    1. 在 https://modelscope.cn/my/myaccesstoken 生成访问令牌（只需一次）
    2. 设置环境变量：$env:MS_TOKEN='xxxx'

用法：
    python -B tools\\modelscope_push.py --check                     # 只验证令牌
    python -B tools\\modelscope_push.py --repo AsterAI-NEXT-Me      # 建仓 + 上传
    python -B tools\\modelscope_push.py --repo AsterAI-NEXT-Me --files <路径> [...]

默认上传：
    D:\\AsterAI\\models\\aster-3b-v6.q4_K_M.gguf
    dist\\release\\AsterAI-v1.0.7-src.7z
    dist\\release\\checksums.sha256
    docs\\models\\模型卡.md（若存在）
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
API = "https://www.modelscope.cn/api/v1"
HOST = "www.modelscope.cn"
DEFAULT_FILES = [
    Path(r"D:\AsterAI\models\aster-3b-v6.q4_K_M.gguf"),
    ROOT / "dist" / "release" / "AsterAI-v1.0.7-src.7z",
    ROOT / "dist" / "release" / "checksums.sha256",
    ROOT / "docs" / "models" / "模型卡.md",
]


def token() -> str:
    t = os.environ.get("MS_TOKEN", "").strip()
    if not t:
        raise SystemExit("缺少环境变量 MS_TOKEN（魔搭访问令牌）")
    return t


def api(path: str, method: str = "GET", payload: dict | None = None, tok: str | None = None) -> dict:
    url = f"{API}{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise SystemExit(f"HTTP {e.code} {path}: {body[:400]}")
    return json.loads(body or "{}")


def whoami(tok: str) -> dict:
    for path in ("/users/me", "/auth/me", "/user/me"):
        try:
            data = api(path, tok=tok)
            if data:
                return data
        except SystemExit:
            continue
    raise SystemExit("令牌校验失败：三个 me 接口都不通，请确认令牌有效")


def ensure_repo(tok: str, name: str, license_: str = "Apache-2.0") -> str:
    me = whoami(tok)
    user = (me.get("Data") or me.get("data") or {}).get("Name") or (me.get("Data") or {}).get("name") or "?"
    print(f"账号：{user}")
    payload = {
        "Name": name,
        "License": license_,
        "Visibility": 1,          # 1 = 公开
        "Description": "AsterAI NEXT Me 本地模型与引擎（陪伴型智能体，自有语料自研 SFT）",
        "ModelType": "text-generation",
    }
    try:
        api("/models", "POST", payload, tok=tok)
        print(f"已创建模型仓库 {user}/{name}")
    except SystemExit as e:
        msg = str(e)
        if "409" in msg or "exist" in msg.lower():
            print(f"模型仓库已存在：{user}/{name}")
        else:
            raise
    return f"{user}/{name}"


def run(cmd: list[str], cwd: Path | None = None) -> str:
    r = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"命令失败：{' '.join(cmd)}\n{r.stdout[-800:]}\n{r.stderr[-800:]}")
    return r.stdout


def push(repo_id: str, tok: str, files: list[Path]) -> None:
    missing = [str(f) for f in files if not f.exists()]
    if missing:
        print("跳过不存在的文件：", *missing, sep="\n  ")
    files = [f for f in files if f.exists()]
    if not files:
        raise SystemExit("没有可上传的文件")

    workdir = Path(tempfile.mkdtemp(prefix="ms-"))
    try:
        url = f"https://oauth2:{tok}@{HOST}/{repo_id}.git"
        print(f"克隆 {repo_id} …")
        run(["git", "clone", "--depth", "1", url, str(workdir / "repo")])
        repo = workdir / "repo"
        run(["git", "lfs", "install", "--local"], cwd=repo)
        for f in files:
            pattern = f"*.{f.suffix.lstrip('.')}" if f.suffix else f.name
            run(["git", "lfs", "track", pattern], cwd=repo)
        for f in files:
            dest = repo / f.name
            print(f"复制 {f.name} ({f.stat().st_size / 1e9:.2f} GB) …")
            shutil.copy2(f, dest)
        run(["git", "add", "-A"], cwd=repo)
        run(["git", "-c", "user.name=Aster", "-c", "user.email=3846300706@qq.com",
             "commit", "-m", "release: NEXT Me beta 0.3 模型与引擎"], cwd=repo)
        print("推送 LFS 对象（大文件，耐心等）…")
        run(["git", "push", "origin", "HEAD"], cwd=repo)
        print(f"完成：https://{HOST}/models/{repo_id}")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--repo", default="AsterAI-NEXT-Me")
    ap.add_argument("--files", nargs="*")
    args = ap.parse_args()

    tok = token()
    if args.check:
        me = whoami(tok)
        print("令牌有效：", json.dumps(me, ensure_ascii=False)[:200])
        return 0

    repo_id = ensure_repo(tok, args.repo)
    files = [Path(p) for p in args.files] if args.files else DEFAULT_FILES
    push(repo_id, tok, files)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
