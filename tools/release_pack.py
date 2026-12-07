#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发布打包：源码包 / 种子包 / 整包，并按平台限制切片。

容量事实（2026-12-07 实测）：
    GitHub  单个 Release 资产上限 2 GiB = 2,147,483,648 B；仓库不限总量（建议 <5 GB）
    Gitee   单仓库总量上限 1 GiB，Release 附件还有单独上限（更小）→ 只放源码

用法：
    python -B tools\\release_pack.py --src          # 只打源码包（1 MB 级）
    python -B tools\\release_pack.py --seed         # 种子包：模型 Q4 + 引擎 + 说明
    python -B tools\\release_pack.py --full         # 整包：源码 + 模型 + 引擎
    python -B tools\\release_pack.py --split <file> # 按 1.9 GiB 切片（GitHub 用）

产物统一写 dist\\release\\，并生成 checksums.sha256。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist" / "release"
MODEL = ROOT / "models" / "aster-3b-next-beta.q4_K_M.gguf"  # 不存在时用环境变量 ASTER_MODEL
ENGINE_CANDIDATES = [
    Path(r"D:\AsterAI\engine"),
    ROOT / "engine",
]
SEVENZIP = Path(r"D:\App\7-Zip\7z.exe")
SPLIT_BYTES = 1_900 * 1024 * 1024  # 1.9 GiB，留出 GitHub 2 GiB 余量


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sevenzip() -> str:
    if SEVENZIP.exists():
        return str(SEVENZIP)
    exe = shutil.which("7z")
    if exe:
        return exe
    raise SystemExit("找不到 7z.exe，请装 7-Zip 或改 SEVENZIP 常量")


def pack(out: Path, items: list[Path], store_only: bool = False) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    cmd = [sevenzip(), "a", "-t7z", str(out)] + [str(i) for i in items]
    cmd.insert(2, "-mx0" if store_only else "-mx1")  # 快、省时间；模型本身不可压
    cmd.insert(2, "-y")
    print("打包：", out.name)
    t = time.time()
    subprocess.run(cmd, check=True, cwd=str(ROOT), stdout=subprocess.DEVNULL)
    print(f"  完成 {out.stat().st_size / 1e9:.2f} GB，用时 {time.time() - t:.0f}s")
    return out


def src_pack(tag: str) -> Path:
    out = DIST / f"AsterAI-{tag}-src.7z"
    return pack(out, [ROOT / name for name in ("agent_gui.py", "tools", "mods", "tests", "docs", "README.md", "AGENTS.md")])


def seed_pack(tag: str) -> Path:
    model = Path(os.environ.get("ASTER_MODEL", str(MODEL)))
    if not model.exists():
        raise SystemExit(f"模型不存在：{model}（用 ASTER_MODEL 指定）")
    engine = next((p for p in ENGINE_CANDIDATES if p.exists()), None)
    if engine is None:
        raise SystemExit("找不到引擎目录（D:\\AsterAI\\engine）")
    out = DIST / f"AsterAI-{tag}-seed.7z"
    return pack(out, [model, engine], store_only=True)


def split(path: Path) -> list[Path]:
    data = path.read_bytes()
    parts = []
    for i, start in enumerate(range(0, len(data), SPLIT_BYTES), start=1):
        part = path.with_name(f"{path.name}.{i:03d}")
        part.write_bytes(data[start:start + SPLIT_BYTES])
        parts.append(part)
        print(f"  {part.name}  {part.stat().st_size / 1e6:.0f} MB")
    return parts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="v1.0.7")
    ap.add_argument("--src", action="store_true")
    ap.add_argument("--seed", action="store_true")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--split", metavar="FILE")
    args = ap.parse_args()

    DIST.mkdir(parents=True, exist_ok=True)
    made: list[Path] = []
    if args.src:
        made.append(src_pack(args.tag))
    if args.seed:
        made.append(seed_pack(args.tag))
    if args.full:
        model = Path(os.environ.get("ASTER_MODEL", str(MODEL)))
        engine = next(p for p in ENGINE_CANDIDATES if p.exists())
        out = DIST / f"AsterAI-{args.tag}-full.7z"
        made.append(pack(out, [ROOT / "agent_gui.py", ROOT / "tools", ROOT / "mods",
                               ROOT / "tests", ROOT / "docs", model, engine], store_only=True))
    if args.split:
        made.extend(split(Path(args.split)))

    if made:
        lines = [f"{sha256(p)}  {p.name}" for p in made]
        (DIST / "checksums.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
        for idx, line in enumerate(lines):
            print(line.split("  ")[1], " ", line.split("  ")[0][:16], "...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
