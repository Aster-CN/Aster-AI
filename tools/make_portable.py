# -*- coding: utf-8 -*-
r"""生成「便携版」目录：点开 启动.bat 就能用，不是安装包。

    python -B tools\make_portable.py --out D:\AsterAI-portable
    python -B tools\make_portable.py --out D:\AsterAI-portable --engine D:\office\lab\engines\next --data-from D:\office\lab\homes\_next_home

结构（一个目录，整包拷走仍然有效）：

    AsterAI-portable\
      app\        主体、mods、assets、docs、tools
      engine\     llama-server + DLL + cuda_v13 + models\<一个 gguf>
      data\       灵魂 / 记忆 / SQL 记忆库（没有就从默认值建，首次启动自动补）
      启动.bat
      README-便携版.md

约定：
- 只用相对路径：soul 里的 model_path 写作 `..\engine\models\x.gguf`，整目录搬家不失效；
- 首次启动时 data\ 里缺什么就补什么（agent_gui.ensure_home_files）；
- 不写注册表、不建快捷方式、不申请管理员权限。
"""
import argparse
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

BAT = r"""@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "ASTER_HOME=%~dp0data"
set "ASTER_ENGINE_DIR=%~dp0engine"
if not exist "%~dp0data" mkdir "%~dp0data"

set "PYW="
for %%i in (pythonw.exe) do if not "%%~$PATH:i"=="" set "PYW=%%~$PATH:i"
if "%PYW%"=="" if exist "D:\Dev\Python\pythonw.exe" set "PYW=D:\Dev\Python\pythonw.exe"
if "%PYW%"=="" (
  echo 没有找到 pythonw.exe。
  echo 这台机器需要 Python 3.11+ 才能跑 AsterAI。装好后重新双击本文件。
  pause
  exit /b 1
)
start "" "%PYW%" "%~dp0app\agent_gui.py"
endlocal
"""

# 开始菜单快捷方式：不写注册表、不装服务，只放一个 .lnk（卸载就是删它）。
# 提示语用 ASCII：cmd 在 GBK 代码页下解析 UTF-8 中文会截断命令（曾出现 'ershell' is not recognized）。
INSTALL_BAT = r"""@echo off
chcp 65001 >nul
setlocal
set "ROOT=%~dp0"
set "LNK=%APPDATA%\Microsoft\Windows\Start Menu\Programs\AsterAI DEMO.lnk"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%LNK%'); $s.TargetPath='%ROOT%启动.bat'; $s.WorkingDirectory='%ROOT%'; $s.IconLocation='%ROOT%app\assets\AsterAI.ico'; $s.Description='AsterAI portable DEMO'; $s.Save()"
if errorlevel 1 goto fail
echo [OK] Start Menu shortcut created: AsterAI DEMO
echo Data stays in "%ROOT%data\". To uninstall, run 卸载.bat.
goto end
:fail
echo [FAIL] Could not create the shortcut. You can drag 启动.bat to the Start Menu manually.
:end
pause
"""

UNINSTALL_BAT = r"""@echo off
chcp 65001 >nul
setlocal
set "LNK=%APPDATA%\Microsoft\Windows\Start Menu\Programs\AsterAI DEMO.lnk"
if not exist "%LNK%" goto none
del "%LNK%"
echo [OK] Start Menu shortcut removed.
goto tail
:none
echo [SKIP] No Start Menu shortcut found.
:tail
echo.
echo Your data in "%~dp0data\" was NOT touched - that is Aster's soul and memory.
echo To clean everything: delete the whole folder:
echo   %~dp0
pause
"""


def _copy_tree(src, dst, ignore=None):
    if not os.path.isdir(src):
        return 0
    n = 0
    for name in sorted(os.listdir(src)):
        s = os.path.join(src, name)
        d = os.path.join(dst, name)
        if ignore and ignore(name, s):
            continue
        if os.path.isdir(s):
            n += _copy_tree(s, d, ignore)
        else:
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)
            n += 1
    return n


def _skip(name, path):
    if name in ("__pycache__", ".testtmp", ".git", "dist", "build"):
        return True
    if name.startswith(".") and os.path.isfile(path):
        return True          # .gitignore 之类
    if name.endswith((".pyc", ".log", ".pid", ".tmp")):
        return True
    return False


def _pick_gguf(models_dir):
    if not os.path.isdir(models_dir):
        return None
    names = [f for f in sorted(os.listdir(models_dir)) if f.lower().endswith(".gguf")]
    if not names:
        return None
    fresh = [f for f in names if not any(h in f.lower() for h in ("qwen", "legacy"))]
    return os.path.join(models_dir, (fresh or names)[0])


def _write_soul(data_dir, model_rel):
    soul_path = os.path.join(data_dir, "aster_soul.json")
    soul = {}
    if os.path.exists(soul_path):
        try:
            with open(soul_path, encoding="utf-8") as f:
                soul = json.load(f)
        except Exception:
            soul = {}
    soul.setdefault("backends", {})["local"] = soul.get("backends", {}).get("local") or {
        "base_url": "http://127.0.0.1:11434/v1", "model": "aster", "api_key": "", "note": "本地"}
    soul.setdefault("backends", {}).setdefault("cloud", {"base_url": "", "model": "", "api_key": "", "note": "云端"})
    soul["engine_dir"] = ""
    soul["model_path"] = model_rel
    soul.setdefault("mods", {})
    with open(soul_path, "w", encoding="utf-8") as f:
        json.dump(soul, f, ensure_ascii=False, indent=2)


def build(out, engine, model_name=None, data_from=None, with_data=True):
    out = os.path.abspath(out)
    app = os.path.join(out, "app")
    eng = os.path.join(out, "engine")
    data = os.path.join(out, "data")
    for d in (app, eng, data):
        os.makedirs(d, exist_ok=True)

    # 1) 主体
    shutil.copy2(os.path.join(ROOT, "agent_gui.py"), os.path.join(app, "agent_gui.py"))
    for sub in ("mods", "assets", "docs", "tools"):
        _copy_tree(os.path.join(ROOT, sub), os.path.join(app, sub), _skip)
    for f in ("README.md", "LICENSE", "NOTICE.md", "AUTHORS.md", "AGENTS.md", "CHANGELOG.md", "requirements.txt"):
        src = os.path.join(ROOT, f)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(app, f))

    # 2) 引擎（原样拷，含 cuda_v13）
    n_eng = 0
    for name in sorted(os.listdir(engine)):
        s, d = os.path.join(engine, name), os.path.join(eng, name)
        if os.path.isdir(s):
            n_eng += _copy_tree(s, d)
        else:
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)
            n_eng += 1

    # 3) 模型：统一一个名字，soul 里写相对路径
    src_model = os.path.join(engine, "models", model_name) if model_name else _pick_gguf(os.path.join(engine, "models"))
    if not src_model or not os.path.exists(src_model):
        raise SystemExit("引擎目录里没有可用的 gguf：" + str(src_model))
    dst_model_name = "aster-3b-v1.0.0.q4_K_M.gguf"     # 默认布局认这个名字，换脑不换路径
    os.makedirs(os.path.join(eng, "models"), exist_ok=True)
    shutil.copy2(src_model, os.path.join(eng, "models", dst_model_name))

    # 4) 数据
    if with_data and data_from:
        for name in ("aster_soul.json", "aster_memory.json", "aster_cloud.db"):
            src = os.path.join(data_from, name)
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(data, name))
    _write_soul(data, os.path.join("..", "engine", "models", dst_model_name))

    # 5) 启动件
    with open(os.path.join(out, "启动.bat"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write(BAT)
    with open(os.path.join(out, "安装到开始菜单.bat"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write(INSTALL_BAT)
    with open(os.path.join(out, "卸载.bat"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write(UNINSTALL_BAT)
    with open(os.path.join(out, "VERSION.txt"), "w", encoding="utf-8") as f:
        f.write("AsterAI 便携版\n模型：Aster 3.5B · powered by Aster NEXT-beta（预览）\n"
                "应用：v1.0.6-beta\n说明：点开 启动.bat 即用；首次启动会自动补齐 data\\ 里的灵魂与记忆。\n")
    with open(os.path.join(out, "README-便携版.md"), "w", encoding="utf-8") as f:
        f.write("# AsterAI 便携版\n\n"
                "1. 双击 `启动.bat`。\n"
                "2. 第一次启动会自己建 `data\\` 里的灵魂、记忆与 SQL 记忆库，并把大脑预热一遍（约 20~45 秒）。\n"
                "3. 换电脑/换盘符：整个目录拷走即可，配置里没有绝对路径。\n"
                "4. 想换大脑：把新的 `.gguf` 放进 `engine\\models\\`，在应用里 `/导入大脑`，或直接替换同名文件。\n"
                "5. 想让它在开始菜单出现：双击 `安装到开始菜单.bat`（只放一个快捷方式，不写注册表）；\n"
                "   不想要了双击 `卸载.bat` —— 它只删快捷方式，**不删 `data\\`**。\n"
                "6. 没有独立显卡也能跑（`ASTER_PROFILE=igpu`），手机端见 `app\\docs\\architecture\\121mL.md`。\n")
    return {"out": out, "engine_files": n_eng, "model": os.path.basename(src_model),
            "model_mb": round(os.path.getsize(src_model) / 1048576.0, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="便携版目录")
    ap.add_argument("--engine", default=os.path.join(ROOT, "..", "lab", "engines", "next"),
                    help="引擎目录（含 llama-server.exe 与 models\\*.gguf）")
    ap.add_argument("--model", default=None, help="指定 models 里的哪个 gguf")
    ap.add_argument("--data-from", default=None, help="用哪个 home 的数据做种子（不给则只建空壳）")
    ap.add_argument("--no-data", action="store_true", help="不带任何数据（纯粹空壳）")
    a = ap.parse_args()
    info = build(a.out, os.path.abspath(a.engine), a.model, a.data_from,
                 with_data=not a.no_data)
    print("✅ 便携版已生成：%(out)s" % info)
    print("   引擎文件 %(engine_files)d 个；模型 %(model)s（%(model_mb)s MB）" % info)
    print("   下一步：双击 " + os.path.join(info["out"], "启动.bat"))


if __name__ == "__main__":
    main()
