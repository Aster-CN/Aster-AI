#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""资料库白名单：默认可信源可「直通更新」，不必逐卡审核。

分级：
- A 级（官方/权威）：wikipedia、MDN、Python 官方文档、微软 Learn、ModelScope、HuggingFace
  → 直通可信层，只做「原文可回查 + 去重 + 限流 + 批量快照」，不需要人工；
- B 级（可信技术站）：github.com 文档、pypi.org、readthedocs.io
  → 进沙箱，多源一致后晋升；
- C 级（其他）：一律沙箱，单源不晋升。

用户可在设置里增删白名单，但**删掉域名只影响之后，不追溯删卡**（可整批回滚）。
"""
from __future__ import annotations

from urllib.parse import urlparse

TIER_A = (
    "wikipedia.org",
    "wikimedia.org",
    "docs.python.org",
    "python.org",
    "developer.mozilla.org",
    "learn.microsoft.com",
    "docs.microsoft.com",
    "modelscope.cn",
    "huggingface.co",
    # 开源项目官方文档（安全、开放、可回查）
    "nodejs.org",
    "docs.rs",
    "rust-lang.org",
    "kubernetes.io",
    "docs.docker.com",
    "go.dev",
    "postgresql.org",
    "git-scm.com",
    "llvm.org",
)
TIER_B = (
    "github.com",
    "readthedocs.io",
    "pypi.org",
    "npmjs.com",
    "stackoverflow.com",
    "gov.cn",
    "edu.cn",
)

# 自家仓库：域名本身可能是 B 级，但这些路径直通（我们自己的发布内容）
TIER_A_PATHS = (
    ("github.com", "/asternext/"),
    ("github.com", "/aster-ded/"),
    ("gitee.com", "/asternext/"),
    ("gitee.com", "/aster-ded/"),
    ("modelscope.cn", "/asternext/"),
)


def host_of(url: str) -> str:
    """取 host，去掉 www. 与端口，小写。"""
    try:
        p = urlparse((url or "").strip())
        host = (p.hostname or "").lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def _match(host: str, domains: tuple[str, ...]) -> bool:
    return any(host == d or host.endswith("." + d) for d in domains)


def _path_of(url: str) -> str:
    try:
        return (urlparse((url or "").strip()).path or "/").lower()
    except ValueError:
        return "/"


def tier_of(url: str) -> str:
    """返回 'A' / 'B' / 'C'。"""
    host = host_of(url)
    if not host:
        return "C"
    path = _path_of(url)
    for rule_host, prefix in TIER_A_PATHS:
        if (host == rule_host or host.endswith("." + rule_host)) and path.startswith(prefix):
            return "A"
    if _match(host, TIER_A):
        return "A"
    if _match(host, TIER_B):
        return "B"
    return "C"


def can_direct(url: str) -> bool:
    """A 级直通：可直接写可信层（仍要过原文回查/去重/限流）。"""
    return tier_of(url) == "A"


def needs_review(url: str) -> bool:
    """C 级：单源不得晋升，只能进沙箱。"""
    return tier_of(url) == "C"
