# -*- coding: utf-8 -*-
"""模型分支：一份底座 + Le / p 两个适配器（NEXT Me2 产品线）。

设计见 docs/architecture/产品线策略-Me2-Le与Me2-p-2026-12-11.md：
- 底座（mix7030）只有一份，冻结；
- Le 与 p 都是底座上的 LoRA，发布时各自合并成 gguf；
- 客户端默认不选分支，按模式自动路由，缺位时降级。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

BRANCHES = ("Le", "p")

# 模式 → 首选分支（第二项为降级）
MODE_PREFERENCE = {
    "companion": ("Le", "p"),
    "main": ("p", "Le"),
    "daily": ("p", "Le"),
    "agent": ("p", "Le"),
}


def load_manifest(path) -> dict:
    """读取并校验分支清单；字段不全就抛 ValueError。"""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("manifest 必须是对象")
    base = data.get("base")
    if not isinstance(base, dict) or not base.get("name") or not base.get("version"):
        raise ValueError("manifest.base 需要 name 与 version")
    adapters = data.get("adapters")
    if not isinstance(adapters, dict):
        raise ValueError("manifest.adapters 必须是对象")
    for branch, item in adapters.items():
        if branch not in BRANCHES:
            raise ValueError(f"未知分支：{branch}")
        base_version = f"{base['name']}-{base['version']}"
        if item.get("compatible_base") and item["compatible_base"] != base_version:
            # 允许存在，但会被当成“不兼容”，加载时拒绝
            continue
    return data


def base_version(manifest: dict) -> str:
    base = manifest.get("base") or {}
    return f"{base.get('name')}-{base.get('version')}"


def adapter_installed(manifest: dict, branch: str, exists=os.path.exists) -> bool:
    item = (manifest.get("adapters") or {}).get(branch) or {}
    path = item.get("path")
    return bool(path) and exists(path)


def adapter_compatible(manifest: dict, branch: str) -> bool:
    item = (manifest.get("adapters") or {}).get(branch) or {}
    req = item.get("compatible_base")
    return not req or req == base_version(manifest)


def usable(manifest: dict, branch: str, exists=os.path.exists) -> bool:
    return adapter_installed(manifest, branch, exists=exists) and adapter_compatible(manifest, branch)


def installed_branches(manifest: dict, exists=os.path.exists) -> list:
    return [b for b in BRANCHES if usable(manifest, b, exists=exists)]


def preference(mode: str) -> tuple:
    return MODE_PREFERENCE.get((mode or "").strip().lower(), ("p", "Le"))


def resolve(mode: str, manifest: dict, exists=os.path.exists, override: str | None = None):
    """返回 (branch, reason)。branch 为 None 表示只能用底座默认语气。"""
    if override in BRANCHES and usable(manifest, override, exists=exists):
        return override, "用户指定"
    first, fallback = preference(mode)
    if usable(manifest, first, exists=exists):
        return first, f"模式 {mode} 首选 {first}"
    if usable(manifest, fallback, exists=exists):
        return fallback, f"{first} 未就位，降级到 {fallback}"
    return None, "未安装分支，使用底座默认语气"


def describe(manifest: dict, exists=os.path.exists) -> dict:
    return {
        "base": base_version(manifest),
        "installed": installed_branches(manifest, exists=exists),
        "Le": {"installed": adapter_installed(manifest, "Le", exists=exists),
               "compatible": adapter_compatible(manifest, "Le")},
        "p": {"installed": adapter_installed(manifest, "p", exists=exists),
              "compatible": adapter_compatible(manifest, "p")},
    }
