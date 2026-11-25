# 运行区目录整理方案 v2（2026-11-25，按你的想法改）

> v1（app/data/engine 三层）已被本版取代。本版按用户的想法：**引擎、模型、mod、日志各自成文件夹，文件夹外只留简洁的 121 主体。**

## 目标结构

```
D:\AsterAI\runtime\
  ── 121 主体（文件夹外，只有这些）──
  agent_gui.py            1 个 Python 主体
  aster_soul.json         灵魂
  aster_memory.json       本地记忆
  aster_cloud.db          SQL 记忆库
  启动.bat                启动器（设 ASTER_HOME=. / ASTER_ENGINE_DIR=engine）
  README.md

  ── 各自成文件夹 ──
  engine\                 llama-server + DLL + cuda_v13（引擎，4.5 GB 主体在这）
  models\                 所有 .gguf（3.5B 与 legacy 两份）
  mods\                   net_read / locate / lang / web_bridge
  logs\                   agent.log、llama-server.log、llama-server.pid
  tools\  tests\  docs\  assets\     开发与文档（本来就是文件夹）
  _backups\               运维备份
  仓库\git-code\          红区镜像（要不要动，单独批）
```

根目录从 **24 个平铺文件** 降到 **6 个文件 + 9 个文件夹**，而且 6 个文件全是「121 本体」——一眼能说出哪个是骨架、哪个是大脑、哪个是记忆。

## 代码侧已就绪（已改完、已测）

| 需求 | 实现 | 状态 |
|---|---|---|
| 模型独立成 `models\` | 新增 `_model_dirs()`：`<HOME>\models` 优先，其次 `engine\models`；`embedded_model_path()` 用这个顺序 | ✅ 已改 |
| 日志独立成 `logs\` | 新增 `_logs_dir()`；`LOG_PATH`、`PID_FILE`、`llama-server.log` 全部进 `logs\`；建不出目录时退回 HOME 不崩 | ✅ 已改 |
| mod 文件夹 | `_app_root()` 已支持 `HOME\mods` 或 `APP_DIR\mods` | ✅ 本来就有 |
| 引擎文件夹 | `ASTER_ENGINE_DIR=engine` | ✅ 本来就有 |
| 测试 | `test_home_env` 两处断言改为 `logs\agent.log`；`test_portable` 新增 `ModelsAndLogsFolderTest`（models 优先、logs 目录自动建） | ✅ `Ran 618 tests OK (skipped=3)` |

## 搬迁步骤（等批准后执行，约 1 分钟）

1. 确认 `pythonw` / `llama-server` 进程为 0（迁移前必须）。
2. 建 `logs\`、`models\`、`仓库\`（如批准）。
3. 搬：
   - `engine\models\*.gguf` → `models\`（**两份都搬**：`aster-3b-next-beta.q4_K_M.gguf` 2.06 GB、`aster-3b-qwen25-legacy.q4_K_M.gguf` 1.84 GB）
   - 根目录 `agent.log`、`llama-server.log`、`llama-server.pid` → `logs\`
   - `git-code\` → `仓库\git-code\`（红区，需明确批准；不批准就留在根目录）
4. 改 soul：`model_path` → `models\aster-3b-next-beta.q4_K_M.gguf`（仍相对路径）。
5. 写 `启动.bat`（ASCII 提示 + CRLF，和便携版同一套）。
6. 验证：
   - `app` 侧 `python -B -m unittest discover -s tests` → 应仍 618 例全绿
   - `python tools\verify_runtime.py` → 「✅ 骨架 / 模型 / 本体」「[便携] ✅ soul 里没有绝对路径」
   - `python tools\bm_report.py` → 「✅ 121-BM 完整」，模型应指向 `models\…`
   - 双击 `启动.bat` 真跑一轮（就绪 + 预热 + 一句问答）
7. 回滚：所有移动先写 `_backups\layout-20261125\move-log.txt`（源→目标），可逐条移回。

## 风险

| 风险 | 对策 |
|---|---|
| 引擎在跑 → 文件占用 | 迁移前检查进程；有则停掉 |
| 搬模型后 soul 还指旧路径 | 第 4 步同步改 soul；`verify_runtime` 会拦住 |
| `git-code` 红区 | 默认不动 |
| 旧日志丢失 | 是 move 不是 delete，`logs\` 里仍在 |
| 桌面快捷方式 | `启动.bat` 仍在根目录，路径不变 |

## 不做

- 不动 `engine\` 里的 DLL 与 cuda_v13（只把 gguf 提出去）。
- 不动数据内容（只挪位置）。
- 不重打 dist、不推 gitee。

## 花费

全本地：移动 ~1 分钟、验证 ~5 分钟（含一次真机启动）。¥0（会话另计）。

## 执行结果（2026-11-25 13:0x，已落地运行区）

- 代码先同步 → 再移动，全程记 `_backups\layout-20261125\move-log.txt`，soul 备份 `_backups\layout-20261125\aster_soul.json.bak`。
- `models\` 收纳 `aster-3b-next-beta.q4_K_M.gguf`（2064 MB）与 `aster-3b-qwen25-legacy.q4_K_M.gguf`（1840 MB）；`logs\` 收纳 `agent.log` / `llama-server.log` / `llama-server.pid`；空的 `engine\models` 已删。
- soul：`model_path` = `models\aster-3b-next-beta.q4_K_M.gguf`（相对路径，整目录可搬）。
- 新增 `启动.bat`（ASCII 提示 + CRLF）：设 `ASTER_HOME=%~dp0`、`ASTER_ENGINE_DIR=%~dp0engine`，找 `pythonw.exe` 后 `start` 拉起；真机验证 13:03 起 `就绪 22s` 并写入 `logs\agent.log`。
- 根目录最终 **11 个文件 + 10 个文件夹**：`agent_gui.py`、`aster_soul.json`、`aster_memory.json`、`aster_cloud.db`、`training_data.jsonl`、`启动.bat`、`README.md`、`LICENSE`、`NOTICE.md`、`CHANGELOG.md`、`build.spec`。`AGENTS.md`/`AUTHORS.md` → `docs\`，`requirements*.txt`/`train_aster.py`/`.gitignore` → `docs\dev\`。
- 保留在根的原因：`tools\package.py` 需要 `build.spec` 与 `CHANGELOG.md`/`LICENSE`/`NOTICE.md`/`README.md`；`training_data.jsonl` 是活数据（`HOME\training_data.jsonl`）。
- `git-code` 按用户指示未动。
- 已知残留：`save_json` 每次写入都会生成 `*.bak`（`agent_gui.py:1281`）与 `CLOUD_DB + ".bak"`（`:1197`），会在根目录反复出现；当前手工收进 `_backups\root-20261125\`，是否改为 `_backups\auto\` 待定。

## 二次搬迁：运行区进独立大文件夹（2026-11-25 13:4x）

用户要求：`接下来放到单独的大文件夹吧，只放运行区部分，顺便把桌面上AsterAI的图标与路径也一同修改`。

- 新位置：**`D:\AsterAI\runtime`**（大文件夹 `D:\AsterAI\`，目前只放运行区；训练用的 `llama.cpp` / `models` / `train-venv` / `train-out` 留在原 `D:\Aster_AI\`，不再和运行区混住）。
- 同盘 `Move-Item`，489 个文件 / 4,742.4 MB 秒级完成；搬前先停掉 `pythonw` 与 `llama-server`，搬后清掉 `__pycache__` 与 `.testtmp`。
- 桌面快捷方式 `C:\Users\22685\Desktop\Aster_AI.lnk` 已改：目标 `D:\Dev\Python\pythonw.exe`、参数 `"D:\AsterAI\runtime\agent_gui.py"`、工作目录 `D:\AsterAI\runtime`、图标 `D:\AsterAI\runtime\assets\AsterAI.ico`（原先图标是 `,0`，即 pythonw 的默认图标）。
- 全仓库把硬编码的 `D:\Aster_AI\Aster_AI-code` 换成 `D:\AsterAI\runtime`（46 个文件，含 `AGENTS.md`、`tools\verify_runtime.py` 的 `--root` 默认值、`tools\sync_runtime_next.py` 的 `RT`）。
- 顺手修一个真 bug：`tools\aster_dev.py` 的 `redirect_home()` 仍把日志写成 `<home>\agent.log`（`core.LOG_PATH = os.path.join(home, "agent.log")`），与「日志进 `logs\`」的约定冲突 —— 冒烟一次就在运行区根目录留下 `agent.log`。改为写 `<home>\logs\agent.log`（自己建目录，因为 `HOME_DIR` 不在这里改）。
- 验证：`tools\verify_runtime.py`（新默认路径）exit 0、「✅ 骨架 / 模型 / 本体 均在运行区且可用」「[便携] ✅ soul 里没有绝对路径」；桌面快捷方式拉起 13:45:01 → `就绪 21s`、`预热 47s`；运行区根目录 **11 个文件、无 `agent.log` / 无 `.bak`**。
