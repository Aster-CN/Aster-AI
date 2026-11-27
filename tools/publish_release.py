#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把发布物一次传到 GitHub Release（或只体检）。

为什么要它：GitHub 网页在这台机器上会卡死，但 `api.github.com` 与
`uploads.github.com` 一直是 200。走 API 传附件，就不必打开浏览器。

用法：
    set GITHUB_TOKEN=ghp_xxx            # 只给这一个环境变量
    python tools/publish_release.py --dry-run     # 先看要传什么
    python tools/publish_release.py               # 真传
    python tools/publish_release.py --replace     # 同名附件先删再传

Token 权限：classic token 勾 `repo` 即可；fine-grained token 需要
「Contents: Read and write」+「Metadata: Read」。

传完会顺手用 gh-proxy 拉一次 Content-Length 做校验（国内下载走的就是它）。
"""

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.github.com"
UPLOAD = "https://uploads.github.com"
PROXY = "https://gh-proxy.com/"
CHUNK = 4 * 1024 * 1024
LIMIT = 2 * 1024 ** 3 - 1  # GitHub 单附件上限 2 GiB，留一点余量

MIME = {
    ".zip": "application/zip",
    ".gz": "application/gzip",
    ".sha256": "text/plain; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".bat": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".gguf": "application/octet-stream",
    ".part1": "application/octet-stream",
    ".part2": "application/octet-stream",
    ".part3": "application/octet-stream",
}

DEFAULT_ASSETS = (
    "dist/AsterAI-v{ver}.zip",
    "dist/AsterAI-v{ver}.zip.sha256",
    "dist/aster-3b-next-beta.q4_K_M.gguf.part1",
    "dist/aster-3b-next-beta.q4_K_M.gguf.part2",
    "dist/aster-3b-next-beta.q4_K_M.gguf.join.bat",
    "dist/aster-3b-next-beta.q4_K_M.gguf.split-manifest.json",
    "dist/aster-3b-next-beta.q4_K_M.gguf.sha256",
)

DEFAULT_NAME = "工业长城 · AsterAI 第一代 Demo 版（自举模型 NEXT-beta）"


def app_version(root=ROOT):
    """从 agent_gui.py 里读 APP_VERSION，不 import（省得拖起整个界面）。"""
    path = os.path.join(root, "agent_gui.py")
    with open(path, encoding="utf-8") as fh:
        m = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', fh.read(), re.M)
    return m.group(1) if m else "0.0.0"


def mime_of(path):
    name = os.path.basename(path)
    for suffix, kind in MIME.items():
        if name.endswith(suffix):
            return kind
    return "application/octet-stream"


def collect_assets(root, version, extra=()):
    """返回 [(绝对路径, 字节数)]；缺的文件跳过并提示。"""
    out, missing = [], []
    for pattern in list(extra) or list(DEFAULT_ASSETS):
        rel = pattern.format(ver=version)
        path = rel if os.path.isabs(rel) else os.path.join(root, rel)
        if os.path.isfile(path):
            out.append((path, os.path.getsize(path)))
        else:
            missing.append(rel)
    return out, missing


def plan(root, repo, tag, name, body_file, prerelease, extra=()):
    """纯计算，便于 dry-run 与测试。"""
    version = app_version(root)
    assets, missing = collect_assets(root, version, extra)
    body = ""
    if body_file:
        path = body_file if os.path.isabs(body_file) else os.path.join(root, body_file)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                body = fh.read()
    too_big = [p for p, size in assets if size > LIMIT]
    return {
        "repo": repo,
        "tag": tag.format(ver=version),
        "name": name.format(ver=version),
        "body": body,
        "prerelease": prerelease,
        "assets": assets,
        "missing": missing,
        "too_big": too_big,
        "total": sum(size for _, size in assets),
    }


def pretty(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0


def show(d):
    print(f"仓库　　{d['repo']}")
    print(f"标签　　{d['tag']}")
    print(f"标题　　{d['name']}")
    print(f"预览版　{'是' if d['prerelease'] else '否'}")
    print(f"正文　　{len(d['body'])} 字")
    print(f"附件　　{len(d['assets'])} 个 / 合计 {pretty(d['total'])}")
    for path, size in d["assets"]:
        print(f"  · {os.path.basename(path):<48} {pretty(size):>10}")
    for rel in d["missing"]:
        print(f"  ! 缺文件  {rel}")
    for path in d["too_big"]:
        print(f"  ! 超 2 GiB {os.path.basename(path)}")


class PublishError(RuntimeError):
    pass


def request(session, method, url, **kw):
    resp = session.request(method, url, timeout=kw.pop("timeout", 120), **kw)
    if resp.status_code >= 300:
        detail = resp.text[:300].replace("\n", " ")
        raise PublishError(f"{method} {url} -> HTTP {resp.status_code} {detail}")
    return resp


def ensure_release(session, plan_, token):
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    tag = plan_["tag"]
    resp = session.get(f"{API}/repos/{plan_['repo']}/releases/tags/{tag}", headers=headers, timeout=60)
    if resp.status_code == 200:
        rel = resp.json()
        print(f"已有发行版 #{rel['id']}（{tag}），沿用")
        return rel
    if resp.status_code != 404:
        raise PublishError(f"查询发行版失败：HTTP {resp.status_code} {resp.text[:200]}")
    payload = {
        "tag_name": tag,
        "name": plan_["name"],
        "body": plan_["body"],
        "draft": False,
        "prerelease": plan_["prerelease"],
    }
    rel = request(session, "POST", f"{API}/repos/{plan_['repo']}/releases", headers=headers, json=payload).json()
    print(f"已建发行版 #{rel['id']}（{tag}）")
    return rel


def existing_assets(session, repo, release_id, headers):
    resp = session.get(f"{API}/repos/{repo}/releases/{release_id}/assets?per_page=100", headers=headers, timeout=60)
    if resp.status_code != 200:
        return {}
    return {a["name"]: a["id"] for a in resp.json()}


def upload(session, repo, release_id, headers, path):
    name = os.path.basename(path)
    size = os.path.getsize(path)
    url = f"{UPLOAD}/repos/{repo}/releases/{release_id}/assets?name={name}"
    hdrs = dict(headers)
    hdrs["Content-Type"] = mime_of(path)
    print(f"↑ {name}  {pretty(size)}", flush=True)
    with open(path, "rb") as fh:
        resp = session.post(url, headers=hdrs, data=fh, timeout=1800)
    if resp.status_code >= 300:
        raise PublishError(f"上传 {name} 失败：HTTP {resp.status_code} {resp.text[:300]}")
    data = resp.json()
    print(f"  ✓ {data.get('state')}  {pretty(data.get('size') or size)}")
    return data


def verify(session, plan_, release):
    """用 gh-proxy 拉一次头，确认国内那条下载路径是通的。"""
    tag = plan_["tag"]
    for path, size in plan_["assets"]:
        name = os.path.basename(path)
        url = f"{PROXY}https://github.com/{plan_['repo']}/releases/download/{tag}/{name}"
        try:
            resp = session.head(url, timeout=90, allow_redirects=True)
            size_header = resp.headers.get("Content-Length")
            ok = resp.status_code == 200 and size_header and int(size_header) == size
            print(f"  校验 {name}: HTTP {resp.status_code} {size_header or '-'} {'✓' if ok else '✗'}")
        except Exception as exc:  # 校验失败不影响已经传上去的文件
            print(f"  校验 {name}: 跳过（{type(exc).__name__}）")


def main(argv=None):
    ap = argparse.ArgumentParser(description="把发布物传到 GitHub Release")
    ap.add_argument("--repo", default="Aster-CN/Aster-AI")
    ap.add_argument("--tag", default="v{ver}")
    ap.add_argument("--name", default=DEFAULT_NAME)
    ap.add_argument("--body-file", default="docs/releases/gitee-v1.0.6-发布正文.md")
    ap.add_argument("--asset", action="append", default=[], help="额外或替换的附件（相对仓库根）")
    ap.add_argument("--replace", action="store_true", help="同名附件先删再传")
    ap.add_argument("--stable", action="store_true", help="不标预览版")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--token-env", default="GITHUB_TOKEN")
    ap.add_argument("--no-verify", action="store_true")
    args = ap.parse_args(argv)

    plan_ = plan(ROOT, args.repo, args.tag, args.name, args.body_file, not args.stable, args.asset)
    show(plan_)
    if args.dry_run:
        token = os.environ.get(args.token_env, "")
        print(f"\nToken：{'已设置（' + token[:4] + '…）' if token else '缺少 ' + args.token_env}")
        print("（dry-run：没有联网）")
        return 0
    if plan_["too_big"]:
        print("\n有附件超过 2 GiB，先分卷再传。")
        return 2

    token = os.environ.get(args.token_env, "").strip()
    if not token:
        print(f"\n缺少环境变量 {args.token_env}：去 https://github.com/settings/tokens 建一个勾了 repo 的 token。")
        return 2

    import requests

    session = requests.Session()
    session.headers["User-Agent"] = "AsterAI-publish/1.0"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}

    try:
        release = ensure_release(session, plan_, token)
        have = existing_assets(session, plan_["repo"], release["id"], headers)
        for path, size in plan_["assets"]:
            name = os.path.basename(path)
            if name in have:
                if not args.replace:
                    print(f"= {name} 已在发行版里，跳过（要覆盖加 --replace）")
                    continue
                request(session, "DELETE", f"{API}/repos/{plan_['repo']}/releases/assets/{have[name]}", headers=headers)
                print(f"- 已删同名附件 {name}")
            upload(session, plan_["repo"], release["id"], headers, path)
        if not args.no_verify:
            print("\n国内下载路径校验（gh-proxy）：")
            session.headers.pop("User-Agent", None)
            verify(session, plan_, release)
    except PublishError as exc:
        print(f"\n失败：{exc}")
        return 1
    except Exception as exc:
        print(f"\n失败：{type(exc).__name__}: {exc}")
        return 1
    print("\n完成。发行版页面：https://github.com/%s/releases/tag/%s" % (plan_["repo"], plan_["tag"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
