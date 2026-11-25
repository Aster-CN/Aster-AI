# 桌面快捷方式显示「白图标」（Windows）

**现象**：桌面上 `Aster_AI.lnk` 是一个空白文件样子的图标；任务栏、开始菜单可能也一样。
`agent_gui.py` 的窗口图标（标题栏/任务栏）是另一条链，见下面「窗口图标」一节。

## 结论（2026-11-25 实测）

**`.ico` 放在非系统盘（如 `D:\AsterAI\assets\`）时，Explorer 解析 `.lnk` 的
`IconLocation` 会失败**，画成通用「未知文件」图标；把同一个 ico 复制到
`%LOCALAPPDATA%\AsterAI\AsterAI.ico` 并把 `IconLocation` 指过去，就正常了。

同一份 ico 在下列 API 上**全部正常**（所以一开始误判成「ico 坏了」）：

| 检查 | 结果 |
|---|---|
| `IShellItemImageFactory` 渲染 `D:\...\AsterAI.ico` 本身 | 中心 `(255,255,0)`，黄星 |
| `SHGetFileInfo(SHGFI_ICON)` | `iIcon=50`，画出黄星 |
| `ExtractIconEx` | `count=1`，画出黄星 |
| `SHDefExtractIcon` | `hr=0x0`，画出黄星 |
| `IShellItemImageFactory` 渲染 `.lnk` | 中心 `(250,250,250)` ← **白/空白页** |

已排除：图标缓存（全新名字、全新 ico 路径仍然白）、目标程序（换成 `notepad.exe` 仍然白）、
帧编码（全 DIB 版、Pillow 写出的 ico 在 D 盘仍然白）、快捷方式写法（`shell32.dll,3` 正常）。

## 修法

```powershell
python tools\fix_desktop_icon.py            # 放图标到 %LOCALAPPDATA%\AsterAI\ 并重建桌面快捷方式
python tools\fix_desktop_icon.py --check    # 只检查现状
ie4uinit.exe -show                          # 刷新图标缓存
```

`tools\fix_desktop_icon.py` 会做两件事：

1. 把 `assets\AsterAI.ico` 复制到 `%LOCALAPPDATA%\AsterAI\AsterAI.ico`（**必须在系统盘**）；
2. 用 `WScript.Shell` 重建 `桌面\Aster_AI.lnk`，`IconLocation` 指向这份副本。

以后换图标：`python tools\make_icons.py` 生成新的 `assets\AsterAI.ico`，再跑一次
`tools\fix_desktop_icon.py` 把副本更新（否则图标缓存里还是旧图）。

## 窗口图标（另一条链，2026-11-25 修）

`_set_window_icon(root)` 必须**先** `root.iconbitmap(ico)`（设当前窗口，`WM_GETICON` 才有值），
`iconbitmap(default=ico)` 只影响「以后新建的窗口」；`iconphoto(png)` 拿 512 的 PNG 现场缩到
16/24 会发虚，只当没有 ICO 时兜底。探针见 `_diag\probe_icon_timing.py`（工作区里，未入库）。

## 顺带记住的两个坑

- `SHGetFileInfo` 对 `.lnk` 返回的是「快捷方式通用图标」，不能用来判断目标图标是否生效；
  要判断必须用 `IShellItemImageFactory`（`probe_shell_render.py`）。
- `ExtractIconEx` 不跟 `.lnk`，只认图标文件本身。
