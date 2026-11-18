# -*- coding: utf-8 -*-
"""发布前扫描：查工作区与 git 历史里的敏感数据。

用法（仓库根目录）：

    python tools/check_secrets.py            # 只扫当前工作区
    python tools/check_secrets.py --history  # 连历史提交一起扫
    python tools/check_secrets.py --quiet    # 只输出结论

退出码：0 = 干净，1 = 发现问题（可直接当 pre-push 钩子用）。

设计取向：宁可多报，不放过。所有命中都只显示掩码，不把密钥打到屏幕上。
"""

import argparse
import os
import re
import subprocess
import sys

# 已知凭据形态
PATTERNS = [
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}")),
    ("GitHub fine-grained", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("OpenAI / DeepSeek key", re.compile(r"\bsk-[A-Za-z0-9]{16,}")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("Slack token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("私钥块", re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |DSA |PGP )?PRIVATE KEY-----")),
    ("URL 内嵌账号密码", re.compile(r"https?://[^/\s:@]+:[^/\s@]+@(?:gitee|github)\.com")),
    ("Basic 认证头", re.compile(r"Authorization:\s*Basic\s+[A-Za-z0-9+/=]{16,}")),
    ("Bearer 令牌", re.compile(r"Bearer\s+[A-Za-z0-9_\-\.]{24,}")),
]

# 不该进仓库的运行时文件
SENSITIVE_FILES = {
    "aster_soul.json", "aster_memory.json", "aster_cloud.db", "aster_cloud.db.bak",
    "agent.log", "training_data.jsonl", "id_rsa", "id_ed25519", ".netrc",
}
SENSITIVE_SUFFIX = (".pem", ".key", ".p12", ".pfx", ".token", ".kdbx")

SKIP_DIRS = {".git", "__pycache__", ".testtmp", "build", "dist", ".venv", "venv"}
SKIP_SUFFIX = (".exe", ".dll", ".zip", ".7z", ".png", ".jpg", ".jpeg", ".gif",
               ".ico", ".db", ".gguf", ".pyc", ".pdf", ".whl")


def mask(text, keep=4):
    """只露头尾，避免把密钥再打印一遍。"""
    s = text.strip()
    if len(s) <= keep * 2:
        return s[:keep] + "…"
    return s[:keep] + "…" + s[-2:]


def _is_placeholder(snippet):
    """文档里的示例写法（<token>、${GIT_TOKEN}、your_xxx…）不算泄露。"""
    s = snippet.lower()
    markers = ("<", ">", "${", "your_", "your-", "xxx", "***", "…",
               "example.com", "placeholder", "token@", "password@")
    return any(m in s for m in markers)


def _git_files(root):
    """git 会纳入版本管理的文件：已跟踪 + 未忽略的未跟踪。忽略的文件不会发布，跳过。"""
    out = _git(root, "ls-files", "-co", "--exclude-standard", "-z")
    return [p for p in out.split("\0") if p]


def _iter_files(root):
    files = _git_files(root) if os.path.isdir(os.path.join(root, ".git")) else None
    if files is not None:
        for rel in files:
            if rel.lower().endswith(SKIP_SUFFIX):
                continue
            path = os.path.join(root, rel)
            if os.path.isfile(path):
                yield path
        return
    for base, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in names:
            if name.lower().endswith(SKIP_SUFFIX):
                continue
            yield os.path.join(base, name)


def scan_text(text):
    """返回 [(行号, 类型, 掩码片段)]。"""
    hits = []
    for no, line in enumerate(text.splitlines(), 1):
        for kind, pat in PATTERNS:
            m = pat.search(line)
            if m and not _is_placeholder(m.group(0)):
                hits.append((no, kind, mask(m.group(0))))
    return hits


def scan_tree(root):
    """扫工作区：敏感文件名 + 内容里的凭据。"""
    findings = []
    for path in _iter_files(root):
        rel = os.path.relpath(path, root).replace("\\", "/")
        name = os.path.basename(path).lower()
        if name in SENSITIVE_FILES or name.endswith(SENSITIVE_SUFFIX):
            findings.append((rel, 0, "敏感文件", name))
            continue
        try:
            with open(path, "r", encoding="utf-8", errors="strict") as f:
                text = f.read()
        except (UnicodeDecodeError, OSError):
            continue
        for no, kind, snippet in scan_text(text):
            findings.append((rel, no, kind, snippet))
    return findings


def _git(root, *args):
    try:
        out = subprocess.run(["git", "-C", root, *args], capture_output=True,
                             timeout=120, check=False)
        return out.stdout.decode("utf-8", "ignore")
    except Exception:
        return ""


def scan_history(root):
    """扫历史提交里新增的行（只看 + 行，二进制提交会被 git 自动跳过）。"""
    log = _git(root, "log", "-p", "--all", "--no-color", "--no-ext-diff", "-U0")
    findings = []
    commit, path = "?", "?"
    for line in log.splitlines():
        if line.startswith("commit "):
            commit = line[7:15]
        elif line.startswith("+++ b/"):
            path = line[6:]
        elif line.startswith("+") and not line.startswith("+++"):
            for kind, pat in PATTERNS:
                m = pat.search(line)
                if m and not _is_placeholder(m.group(0)):
                    findings.append((f"{path}@{commit}", 0, kind, mask(m.group(0))))
                    break
    return findings


def tracked_sensitive(root):
    """已经被 git 跟踪的敏感文件（比 .gitignore 更硬的证据）。"""
    files = _git(root, "ls-files").splitlines()
    bad = []
    for f in files:
        name = os.path.basename(f).lower()
        if name in SENSITIVE_FILES or name.endswith(SENSITIVE_SUFFIX):
            bad.append(f)
    return bad


def main():
    ap = argparse.ArgumentParser(description="发布前敏感数据扫描")
    ap.add_argument("--history", action="store_true", help="同时扫描 git 历史")
    ap.add_argument("--quiet", action="store_true", help="只输出结论")
    ap.add_argument("--root", default=os.getcwd())
    args = ap.parse_args()
    root = os.path.abspath(args.root)

    findings = scan_tree(root)
    tracked = tracked_sensitive(root)
    hist = scan_history(root) if args.history else []

    if not args.quiet:
        for path, no, kind, snippet in findings:
            loc = f"{path}:{no}" if no else path
            print(f"[工作区] {loc}  {kind}  {snippet}")
        for path, no, kind, snippet in hist:
            print(f"[历史]   {path}  {kind}  {snippet}")
        for f in tracked:
            print(f"[已跟踪] {f}  ← 应该从索引移除")

    total = len(findings) + len(hist) + len(tracked)
    if total == 0:
        print(f"✅ 未发现敏感数据（扫描 {root}，历史={'已扫描' if args.history else '未扫描'}）")
        return 0
    print(f"❌ 发现 {total} 处敏感数据：工作区 {len(findings)} / 历史 {len(hist)} / 已跟踪 {len(tracked)}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
