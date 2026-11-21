# -*- coding: utf-8 -*-
"""打包发布包：onedir 构建 → 把 mods/ 和文档放到 exe 旁边 → 压成 zip。

用法（在仓库根目录）：
    python -B tools/package.py            # 构建 + 打包
    python -B tools/package.py --skip-build   # 只重新打包（dist/AsterAI 已存在）

产物：dist/AsterAI-v<版本>.zip，解压后是一个 AsterAI/ 文件夹，
里面有 AsterAI.exe、_internal/、mods/、docs/ 和说明文件，双击 exe 就能跑。
为什么要 onedir：onefile 每次启动都要把整个包解到 %TEMP%，临时目录不可写时直接起不来；
onedir 启动不写临时目录，引擎和 mods 本来就在 exe 旁边。
"""
import os
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
APP = os.path.join(DIST, "AsterAI")
SPEC = os.path.join(ROOT, "build.spec")

APP_FILES = (
    "build.spec", "CHANGELOG.md", "LICENSE", "NOTICE.md", "README.md",
    "AUTHORS.md", "AGENTS.md", "requirements.txt", "requirements-train.txt",
    "train_aster.py",
)
APP_DIRS = ("mods", "docs", "assets")


def app_version():
    with open(os.path.join(ROOT, "agent_gui.py"), "r", encoding="utf-8") as f:
        m = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', f.read())
    if not m:
        raise SystemExit("读不到 APP_VERSION")
    return m.group(1)


def _rmtree(path):
    """删目录；Windows 上只读文件会挡删除（WinError 5），先去掉只读再删。"""
    def onerror(func, target, exc):
        try:
            os.chmod(target, 0o666)
            func(target)
        except Exception:
            pass
    shutil.rmtree(path, onerror=onerror)


def _copy(src, dst):
    """复制后清掉只读位，否则下次构建删不掉（素材图常带 ReadOnly）。"""
    shutil.copy2(src, dst)
    try:
        os.chmod(dst, 0o666)
    except Exception:
        pass


def build():
    _rmtree(APP)
    subprocess.run([sys.executable, "-m", "PyInstaller", SPEC, "--noconfirm", "--clean"],
                   cwd=ROOT, check=True)


def stage():
    if not os.path.isdir(APP):
        raise SystemExit(f"没有 {APP}，先构建（或去掉 --skip-build）")
    for name in APP_FILES:
        src = os.path.join(ROOT, name)
        if os.path.exists(src):
            _copy(src, os.path.join(APP, name))
    for name in APP_DIRS:
        src = os.path.join(ROOT, name)
        if os.path.isdir(src):
            dst = os.path.join(APP, name)
            shutil.copytree(src, dst, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__", ".testtmp", ".*"))
    for base, dirs, files in os.walk(APP):
        for f in files:
            try:
                os.chmod(os.path.join(base, f), 0o666)
            except Exception:
                pass
    # 别把 __pycache__ / .testtmp 带进发布包
    for base, dirs, _files in os.walk(APP):
        for d in list(dirs):
            if d in ("__pycache__", ".testtmp"):
                _rmtree(os.path.join(base, d))
                dirs.remove(d)


def zip_it(version, app_dir=None):
    app_dir = app_dir or APP
    out = os.path.join(DIST, f"AsterAI-v{version}.zip")
    if os.path.exists(out):
        os.remove(out)
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for base, dirs, files in os.walk(app_dir):
            dirs.sort()
            for f in sorted(files):
                p = os.path.join(base, f)
                arc = "AsterAI/" + os.path.relpath(p, app_dir).replace("\\", "/")
                z.write(p, arc)
                n += 1
    print(f"打包完成: {out}  ({n} 个文件, {os.path.getsize(out) / 1024 / 1024:.1f} MB)")
    return out


def main():
    version = app_version()
    if "--skip-build" not in sys.argv:
        build()
    stage()
    zip_it(version)


if __name__ == "__main__":
    main()
