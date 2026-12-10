#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""首次运行一键补齐：模型 + 推理引擎，全自动，用户只管点一次。

设计：
- 模型：读仓库 latest.json → 下 gguf 到 home/models<br>
- 引擎：下 engine/engine-windows-x64.zip → 解到 home/engine（含 cuda_v13 / cudart）<br>
- 已存在就跳过；sha256 只对模型校验（引擎包按大小/入口文件校验）。

用法：
    python tools\\ensure_env.py --home D:\\AsterAI            # 缺什么补什么
    python tools\\ensure_env.py --home ... --check            # 只检查不下载
    python tools\\ensure_env.py --home ... --with-engine      # 强制补引擎
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import model_fetch  # noqa: E402

REPO = "AsterNEXT/AsterAI-NEXT-Me"
ENGINE_ZIP = "engine/engine-windows-x64.zip"
ENGINE_ENTRY = "llama-server.exe"


def _print_progress(done: int, total: int) -> None:
    pct = done * 100 / total if total else 0
    sys.stdout.write(f"\r  {pct:5.1f}%  {done / 1024 / 1024:8.1f} MB")
    sys.stdout.flush()


def load_soul(home: Path) -> dict:
    p = home / "aster_soul.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return {}


def save_soul(home: Path, soul: dict) -> None:
    p = home / "aster_soul.json"
    p.write_text(json.dumps(soul, ensure_ascii=False, indent=2), encoding="utf-8")


def model_ok(home: Path, soul: dict) -> tuple[bool, str]:
    mp = str(soul.get("model_path") or "")
    if not mp:
        return False, "soul 未配置 model_path"
    full = home / mp
    if not full.exists():
        return False, f"模型文件缺失：{full}"
    if full.suffix.lower() != ".gguf":
        return False, f"不是 gguf：{full}"
    return True, f"{full.name}（{full.stat().st_size / 1e9:.2f} GB）"


def engine_ok(home: Path) -> tuple[bool, str]:
    d = home / "engine"
    exe = d / ENGINE_ENTRY
    if not exe.exists():
        return False, f"引擎缺失：{exe}"
    # GPU 依赖必须平铺在 exe 同目录；旧版把 ggml-cuda 放在 cuda_v13 子目录，
    # llama.cpp 找不到后端会静默退到 CPU（8 tok/s），这里视为未就绪。
    missing = [n for n in ("ggml-cuda.dll", "cudart64_13.dll", "cublas64_13.dll")
               if not (d / n).exists()]
    if missing:
        return False, f"引擎缺 GPU 运行库：{', '.join(missing)}（会退回 CPU）"
    return True, str(d)


def ensure_model(home: Path, soul: dict, quiet: bool = False) -> str:
    ok, detail = model_ok(home, soul)
    if ok:
        return f"模型已就绪：{detail}"
    man = model_fetch.fetch_manifest(REPO)
    rel = man["gguf"]
    dest = home / "models"
    out = model_fetch.download(REPO, rel, dest, expected_sha256=str(man.get("sha256") or ""),
                               progress=None if quiet else _print_progress)
    soul["model_path"] = os.path.relpath(out, home).replace("/", "\\")
    save_soul(home, soul)
    return f"模型下载完成：{out.name}（{out.stat().st_size / 1e9:.2f} GB）"


def _engine_sha() -> str:
    """从 latest.json 读引擎包 sha256；读不到就空串（跳过校验）。"""
    try:
        man = model_fetch.fetch_manifest(REPO)
        eng = man.get("engine") or {}
        return str(eng.get("sha256") or "")
    except Exception:  # noqa: BLE001
        return ""


def ensure_engine(home: Path, quiet: bool = False) -> str:
    ok, detail = engine_ok(home)
    engine_dir = home / "engine"
    if ok:
        return f"引擎已就绪：{detail}"
    engine_dir.mkdir(parents=True, exist_ok=True)
    tmp = home / ".cache"
    tmp.mkdir(parents=True, exist_ok=True)
    zpath = model_fetch.download(REPO, ENGINE_ZIP, tmp, expected_sha256=_engine_sha(),
                                 progress=None if quiet else _print_progress)
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
        root = ""
        if names and names[0].lower().startswith("engine/"):
            root = "engine/"
        for n in names:
            if not n.startswith(root) or n.endswith("/"):
                continue
            rel = n[len(root):]
            target = engine_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(n) as src, open(target, "wb") as dst:
                while True:
                    buf = src.read(1 << 20)
                    if not buf:
                        break
                    dst.write(buf)
    try:
        zpath.unlink()
    except OSError:
        pass
    ok2, detail2 = engine_ok(home)
    if not ok2:
        raise OSError(f"解压后仍缺引擎：{detail2}")
    return f"引擎解压完成：{detail2}"


def main() -> int:
    ap = argparse.ArgumentParser(description="AsterAI 首次运行环境补齐")
    ap.add_argument("--home", default=os.environ.get("ASTER_HOME", r"D:\AsterAI"))
    ap.add_argument("--check", action="store_true", help="只检查，不下载")
    ap.add_argument("--with-engine", action="store_true", help="模型之外也补引擎")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    home = Path(args.home).resolve()
    soul = load_soul(home)

    ok_m, d_m = model_ok(home, soul)
    ok_e, d_e = engine_ok(home)
    if args.check:
        print(f"模型：{'OK' if ok_m else '缺'} {d_m}")
        print(f"引擎：{'OK' if ok_e else '缺'} {d_e}")
        return 0 if (ok_m and ok_e) else 1

    try:
        print("[1/2] " + ensure_model(home, soul, quiet=args.quiet))
        if args.with_engine:
            print("[2/2] " + ensure_engine(home, quiet=args.quiet))
        else:
            print("[2/2] 引擎：" + ("已就绪" if ok_e else "缺失（加 --with-engine 自动补）"))
    except OSError as exc:
        print(f"\n[失败] {exc}")
        return 1
    print("环境补齐完成。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
