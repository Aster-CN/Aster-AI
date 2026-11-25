"""把桌面快捷方式的图标修好（Windows 上踩过的坑，见 docs/troubleshooting/icon-white-on-desktop.md）。

背景：`.ico` 放在 **非系统盘**（例如 `D:\AsterAI\assets\`）时，Explorer 解析
`.lnk` 的 `IconLocation` 会失败并画成"空白文件"图 —— 而同一个 ico 文件本身、
`SHGetFileInfo`、`ExtractIconEx`、`SHDefExtractIcon` 全都正常。把 ico 复制到
`%LOCALAPPDATA%\\AsterAI\\` 再指过去就正常了（实测中心像素 250,250,250 → 255,255,0）。

用法：
    python tools\\fix_desktop_icon.py                # 复制 ico + 重建桌面快捷方式
    python tools\\fix_desktop_icon.py --no-shortcut  # 只把 ico 放到用户目录
    python tools\\fix_desktop_icon.py --check        # 只检查现状
"""

import argparse
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_ICO = os.path.join(APP_DIR, "assets", "AsterAI.ico")
LOCAL_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "AsterAI")
DST_ICO = os.path.join(LOCAL_DIR, "AsterAI.ico")
LNK_NAME = "Aster_AI.lnk"

# 桌面快捷方式指向的解释器与入口；换机器/换目录时改这两个 --python / --home
DEFAULT_PYTHON = sys.executable
DEFAULT_HOME = os.environ.get("ASTER_HOME", r"D:\AsterAI")

PS_TEMPLATE = r"""
$sh = New-Object -ComObject WScript.Shell
$lnk = $sh.CreateShortcut('{lnk}')
$lnk.TargetPath = '{python}'
$lnk.Arguments = '"{entry}"'
$lnk.WorkingDirectory = '{home}'
$lnk.IconLocation = '{ico},0'
$lnk.Description = 'Aster AI (Xing AI)'
$lnk.Save()
"""


def desktop_dir():
    return os.path.join(os.path.expanduser("~"), "Desktop")


def place_icon():
    if not os.path.exists(SRC_ICO):
        raise SystemExit(f"找不到图标：{SRC_ICO}")
    os.makedirs(LOCAL_DIR, exist_ok=True)
    shutil.copy2(SRC_ICO, DST_ICO)
    return DST_ICO


def make_shortcut(python_exe, home, ico):
    entry = os.path.join(home, "agent_gui.py")
    lnk = os.path.join(desktop_dir(), LNK_NAME)
    script = PS_TEMPLATE.format(lnk=lnk.replace("'", "''"), python=python_exe.replace("'", "''"),
                                entry=entry.replace("'", "''"), home=home.replace("'", "''"),
                                ico=ico.replace("'", "''"))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                   check=True, capture_output=True, text=True)
    return lnk


def read_shortcut(lnk):
    script = (
        "$sh = New-Object -ComObject WScript.Shell;"
        f"$l = $sh.CreateShortcut('{lnk}');"
        "Write-Output ($l.TargetPath + '|' + $l.Arguments + '|' + $l.WorkingDirectory + '|' + $l.IconLocation)"
    )
    out = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                         capture_output=True, text=True).stdout.strip()
    keys = ("target", "args", "workdir", "icon")
    return dict(zip(keys, out.split("|")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", default=DEFAULT_PYTHON, help="快捷方式指向的解释器（默认当前解释器）")
    ap.add_argument("--home", default=DEFAULT_HOME, help="运行区目录（含 agent_gui.py）")
    ap.add_argument("--no-shortcut", action="store_true", help="只放图标，不动快捷方式")
    ap.add_argument("--check", action="store_true", help="只报告现状")
    args = ap.parse_args()

    lnk = os.path.join(desktop_dir(), LNK_NAME)
    if args.check:
        print(f"源图标：{SRC_ICO}（{'在' if os.path.exists(SRC_ICO) else '缺'}）")
        print(f"用户目录图标：{DST_ICO}（{'在' if os.path.exists(DST_ICO) else '缺'}）")
        if os.path.exists(lnk):
            for k, v in read_shortcut(lnk).items():
                print(f"  {k:8} {v}")
            bad = os.path.exists(lnk) and not read_shortcut(lnk)["icon"].lower().startswith(
                os.environ.get("LOCALAPPDATA", "").lower())
            print("⚠️ IconLocation 不在用户目录，可能显示空白图" if bad else "✅ 图标位置正常")
        else:
            print(f"桌面没有 {LNK_NAME}")
        return

    ico = place_icon()
    print(f"图标已放到：{ico}（{os.path.getsize(ico)} 字节）")
    if args.no_shortcut:
        return
    lnk = make_shortcut(args.python, args.home, ico)
    print(f"快捷方式：{lnk}")
    for k, v in read_shortcut(lnk).items():
        print(f"  {k:8} {v}")
    print("提示：若桌面仍显示旧图，注销一次或执行 ie4uinit.exe -show 刷新图标缓存。")


if __name__ == "__main__":
    main()
