#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把「本体 + 模型 + 说明」打成一个 7z 整包（可选分卷）。

为什么用 7z：模型是 Q4_K_M 的 gguf，本身已经压过，实测 -mx0 与 -mx9 差不到 1%，
所以整包**用存储**（-mx0）——快、可校验、不浪费时间。它的价值是「一个文件好传」，
不是「变小」。

用法：
    python tools/make_bundle_7z.py                       # 默认整包
    python tools/make_bundle_7z.py --volume 900m         # 切成 900 MB 一卷
    python tools/make_bundle_7z.py --model D:\\x.gguf --seven-zip "C:\\Program Files\\7-Zip\\7z.exe"

产物（默认 dist/）：
    AsterAI-v1.0.6-full.7z (+ .sha256)
    AsterAI-v1.0.6-full.7z.001 / .002 …    （--volume 时）
包内结构：
    AsterAI-v1.0.6-full/启动说明.md
    AsterAI-v1.0.6-full/sha256.txt
    AsterAI-v1.0.6-full/AsterAI-v1.0.6.zip (+ .sha256)
    AsterAI-v1.0.6-full/models/aster-3b-next-beta.q4_K_M.gguf
"""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL = r"D:\AsterAI\models\aster-3b-next-beta.q4_K_M.gguf"
MODEL_NAME = "aster-3b-next-beta.q4_K_M.gguf"
ZIP_CANDIDATES = (
    r"D:\App\7-Zip\7z.exe",
    r"C:\Program Files\7-Zip\7z.exe",
    r"C:\Program Files (x86)\7-Zip\7z.exe",
)

README = """# AsterAI 第一代 Demo 版（v{ver}）

一个压缩包里放了三样东西：应用本体、自举大脑、安装说明。

## 1. 解压

把本目录整个放到你能写的地方（**不要**放 `C:\\Program Files`，那里写不了数据）。
目录长这样：

```
AsterAI-v{ver}-full\\
  启动说明.md              ← 你正在看
  AsterAI-v{ver}.zip       ← 应用本体（便携版，解压即用）
  models\\{model}  ← 自举大脑（2.16 GB）
  sha256.txt               ← 校验清单
```

## 2. 装应用

把 `AsterAI-v{ver}.zip` 解压到你想放的位置，得到：

```
AsterAI\\
  启动.bat
  agent_gui.py
  aster_soul.json / aster_memory.json / aster_cloud.db
  engine\\  models\\  mods\\  logs\\  assets\\  _backups\\
```

## 3. 放大脑

把 `models\\{model}` 复制到应用的 `models\\` 目录：

```
AsterAI\\models\\{model}
```

## 4. 启动

双击 `启动.bat`。第一次启动会建好数据文件、拉起源码里的内嵌大脑，
约 20 秒就绪、40 秒预热完成；界面里只会出一行
`✅ Aster 启动成功 · Aster 3B v{ver} · 4 个 MOD · 用时 …`。

想要桌面图标：右键 `启动.bat` → 发送到 → 桌面快捷方式。

## 5. 校验（可选但建议）

```
certutil -hashfile {model} SHA256
```

期望值见同目录 `sha256.txt`。

## 已知短板

人称偶尔会绕、自我模型不稳、长对话记性约 4/10；这是第一代自举模型的真实水平，
不是配置问题。遇到明显跑偏，点工具栏「✚ 新对话」比继续追问更快。
"""


def find_seven_zip(explicit=None):
    if explicit:
        if os.path.isfile(explicit):
            return explicit
        raise SystemExit(f"找不到 7z：{explicit}")
    for cand in ZIP_CANDIDATES:
        if os.path.isfile(cand):
            return cand
    found = shutil.which("7z") or shutil.which("7za")
    if found:
        return found
    raise SystemExit("没找到 7z.exe：用 --seven-zip 指定，或把 7-Zip 装到默认位置")


def sha256_of(path, chunk=8 * 1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def hardlink_or_copy(src, dst):
    """优先硬链接：同一个卷上不占额外空间，也不多写 2 GB。"""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.link(src, dst)
        return "link"
    except OSError:
        shutil.copy2(src, dst)
        return "copy"


def stage(root, version, model, zip_path, stage_dir):
    """搭一个干净的目录树，7z 只打包它。"""
    if os.path.isdir(stage_dir):
        shutil.rmtree(stage_dir, ignore_errors=True)
    top = os.path.join(stage_dir, f"AsterAI-v{version}-full")
    os.makedirs(top, exist_ok=True)

    how = hardlink_or_copy(zip_path, os.path.join(top, os.path.basename(zip_path)))
    zip_sha = sha256_of(zip_path)
    with open(os.path.join(top, "AsterAI-v%s.zip.sha256" % version), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"{zip_sha}  {os.path.basename(zip_path)}\n")

    model_how = hardlink_or_copy(model, os.path.join(top, "models", MODEL_NAME))
    model_sha = sha256_of(model)

    with open(os.path.join(top, "sha256.txt"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"{model_sha}  models/{MODEL_NAME}\n")
        fh.write(f"{zip_sha}  {os.path.basename(zip_path)}\n")

    with open(os.path.join(top, "启动说明.md"), "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(README.format(ver=version, model=MODEL_NAME))
    return top, {"zip": how, "model": model_how, "zip_sha": zip_sha, "model_sha": model_sha}


def main(argv=None):
    ap = argparse.ArgumentParser(description="把本体与模型打成一个 7z 整包")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--version", default=None)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--zip", default=None, help="应用包，默认 dist/AsterAI-v<ver>.zip")
    ap.add_argument("--out-dir", default=None, help="默认 <root>/dist")
    ap.add_argument("--stage-dir", default=None, help="默认 <root>/.testtmp/bundle_stage")
    ap.add_argument("--seven-zip", default=None)
    ap.add_argument("--volume", default=None, help="分卷大小，例如 900m；不给就是整包")
    ap.add_argument("--mx", default="0", help="压缩级别，默认 0（存储：gguf 压不动）")
    ap.add_argument("--keep-stage", action="store_true")
    args = ap.parse_args(argv)

    root = os.path.abspath(args.root)
    if args.version:
        version = args.version
    else:
        import re
        with open(os.path.join(root, "agent_gui.py"), encoding="utf-8") as fh:
            version = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', fh.read(), re.M).group(1)

    zip_path = args.zip or os.path.join(root, "dist", f"AsterAI-v{version}.zip")
    for label, path in (("应用包", zip_path), ("模型", args.model)):
        if not os.path.isfile(path):
            raise SystemExit(f"{label}不存在：{path}")

    seven = find_seven_zip(args.seven_zip)
    out_dir = args.out_dir or os.path.join(root, "dist")
    stage_dir = args.stage_dir or os.path.join(root, ".testtmp", "bundle_stage")
    os.makedirs(out_dir, exist_ok=True)

    top, info = stage(root, version, args.model, zip_path, stage_dir)
    print(f"暂存目录：{top}")
    print(f"  应用包 {info['zip']} / 模型 {info['model']}（硬链接不占额外空间）")

    archive = os.path.join(out_dir, f"AsterAI-v{version}-full.7z")
    for stale in (archive, archive + ".sha256"):
        if os.path.exists(stale):
            os.remove(stale)
    cmd = [seven, "a", "-t7z", f"-mx{args.mx}", "-mmt", "-bd", "-y"]
    if args.volume:
        cmd.append(f"-v{args.volume}")
    cmd += [archive, os.path.join(stage_dir, f"AsterAI-v{version}-full")]
    print("7z: " + " ".join(cmd))
    code = subprocess.call(cmd)
    if code != 0:
        raise SystemExit(f"7z 失败，退出码 {code}")

    made = sorted(p for p in os.listdir(out_dir) if p.startswith(f"AsterAI-v{version}-full.7z"))
    total = sum(os.path.getsize(os.path.join(out_dir, p)) for p in made)
    print(f"\n产物（{len(made)} 个文件，合计 {total / 1024**3:.2f} GB）：")
    for name in made:
        path = os.path.join(out_dir, name)
        size = os.path.getsize(path)
        print(f"  {name:<44} {size / 1024**2:>10.1f} MB")

    first = made[0]
    digest = sha256_of(os.path.join(out_dir, first))
    with open(os.path.join(out_dir, first + ".sha256"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f"{digest}  {first}\n")
    print(f"\nSHA256({first}) = {digest}")
    print(f"模型 SHA256 = {info['model_sha']}")
    if not args.keep_stage:
        shutil.rmtree(stage_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
