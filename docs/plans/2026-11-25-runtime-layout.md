# 运行区目录整理方案 v2（2026-11-25，按你的想法改）

> v1（app/data/engine 三层）已被本版取代。本版按用户的想法：**引擎、模型、mod、日志各自成文件夹，文件夹外只留简洁的 121 主体。**

## 目标结构

```
D:\AsterAI\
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

## 最终落地（2026-11-25 17:45，用户定稿：只留应用关联文件）

- 运行区整体在 `D:\AsterAI\`（`D:\Aster_AI\Aster_AI-code` 与 `D:\AsterAI\runtime` 两个旧位置都已清空/删除）。
- **只保留应用运行必需的东西**（根目录 6 文件 + 6 文件夹）：
  - 文件：`agent_gui.py`、`aster_soul.json`、`aster_memory.json`、`aster_cloud.db`、`training_data.jsonl`、`启动.bat`
  - 文件夹：`assets\`（图标/立绘）、`engine\`、`models\`、`mods\`、`logs\`、`_backups\`（数据备份）
- 移出运行区的开发/文档文件（`docs\`、`tests\`、`tools\`、`AGENTS.md`、`AUTHORS.md`、`README.md`、`CHANGELOG.md`、`LICENSE`、`NOTICE.md`、`build.spec`、`requirements*.txt`、`train_aster.py`、`.gitignore`）已回到仓库 `D:\office\AsterAI`（暂存备份 `D:\office\_diag\runtime-extra-20261125\`，161 文件 / 0.9 MB）。
- 红区 `git-code` 不随运行区走，单独留在 `D:\Aster_AI\Aster_AI-code\git-code`。
- 配套工具修正：`tools\verify_runtime.py` 的冒烟改为用脚本自身目录下的 `aster_dev.py`（运行区不再带 `tools\` 也能自检），启动脚本检测同时认 `启动.bat`；`tools\aster_dev.py` 的 `redirect_home()` 让日志进 `<home>\logs\`。
- 实机验证：17:41 从 `启动.bat` 起 → 引擎 20 s 就绪、预热 41 s、4 个 mod 就位；`verify_runtime --root D:\AsterAI` exit 0。

## 备份归位（2026-11-25 18:10，用户：`这个问题可能成为了bug`）

**症状**：运行目录里反复冒出 `aster_soul.json.bak`、`aster_cloud.db.bak`，手动收走还会再生。

**根因（两处，都算 bug）**：
1. `save_json()` 每次存盘都 `shutil.copy2(fp, fp + ".bak")`，备份就丢在**数据文件旁边**（运行目录）；`init_cloud_db()` 每次启动再复制一份 `aster_cloud.db.bak`（380 KB）。一晚上十几个。
2. 没有任何「内容没变就别写」的判断：启动时 `init_env` 无条件 `save_json(SOUL_JSON, self.soul)`，灵魂文件每次启动都被重写一遍——多一次无谓的磁盘抖动，也多一个写入崩溃窗口。

**修法**：
- `_backup_dir()` = `<HOME>\_backups\auto`（建不出退回 HOME，只读目录不崩）；`backup_path(fp)` 给出备份落点；`save_json()` 与 `init_cloud_db()` 都改走它。
- `save_json()` 先序列化，和磁盘上现有文本比对：**一字不差就返回 False 不写盘**（不改 mtime、不产 `.bak`）。
- `load_json()` 读坏时：证据存 `evidence_path(fp)`（`_backups\auto\<名>.corrupt`），恢复顺序 `backup_path(fp)` → 老位置 `fp + ".bak"`（升级不丢人格）。
- `tidy_home_backups()`：启动时把运行目录里遗留的 `*.bak` / `*.corrupt` 收进 `_backups\auto\*.legacy.*`（新位置已有更新的备份就直接删旧的），由 `ensure_home_files()` 调用并写一行日志「[备份归位] …」。

**验证**：`tests\test_backup_housekeeping.py` 11 例（备份落点、去抖、坏的恢复、老备份兼容、启动清扫、SQL 库备份）；全仓库 629 例 OK；运行区实机启动 → 引擎 20 s 就绪、预热 41 s，`aster_soul.json` 的 mtime **未变**，根目录 0 个 `.bak`/`.tmp`，`_backups\auto` 里是 `aster_soul.json.bak` + `*.legacy.bak`。
