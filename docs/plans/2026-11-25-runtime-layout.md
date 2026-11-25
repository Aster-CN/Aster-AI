# 运行区与工作区的目录整理方案（2026-11-25）

## 现状

### 运行区 `D:\Aster_AI\Aster_AI-code`（约 4.7 GB，42 项）

现在它同时扮演四个角色，所以看起来乱：

1. **程序**：`agent_gui.py`、`mods\`、`tools\`、`tests\`、`docs\`、`assets\`、`build.spec`、`requirements*.txt`、`train_aster.py`
2. **数据**：`aster_soul.json`、`aster_memory.json`、`aster_cloud.db`、`training_data.jsonl`、`agent.log`、`*.bak`
3. **引擎**：`engine\`（4.5 GB，llama-server + models + cuda_v13）
4. **杂项**：`git-code\`（红区镜像 162 MB）、`_backups\`、`.testtmp\`、`llama-server.log|pid`

根目录 24 个文件平铺，程序与数据混在一起——这就是「乱」的来源。

### 工作区 `D:\office`

已经比较干净：`AsterAI\`（仓库）、`lab\`（实验区）、`archive\`（论文与旧资料）。
只剩一个散落文件 `_test_out.txt`（测试输出），应进 `lab\diag\logs\`。

## 目标结构（运行区）

让运行区长成便携版的样子——**一个目录、三层、一眼能看出哪层是什么**：

```
D:\Aster_AI\Aster_AI-code\
  启动.bat              ← 设 ASTER_HOME=data、ASTER_ENGINE_DIR=engine，再 pythonw app\agent_gui.py
  app\                  ← 程序（可整体替换，升级只动这一层）
    agent_gui.py  mods\  assets\  docs\  tools\  tests\
    train_aster.py  build.spec  requirements*.txt
    README.md  CHANGELOG.md  NOTICE.md  LICENSE  AUTHORS.md  AGENTS.md  .gitignore
  engine\               ← 大脑引擎（不动：llama-server、models、cuda_v13）
  data\                 ← 灵魂 / 记忆 / 数据（可备份、可搬走）
    aster_soul.json  aster_memory.json  aster_cloud.db  training_data.jsonl
    agent.log  agent.prev.log  *.bak-*
  _backups\             ← 运维备份（保持现状）
  仓库\                 ← 只有 git-code（红区，需单独批准才动）
```

**为什么这样分**：

- `app\` 与 `data\` 分开 → 升级 = 换 `app\`，数据不动；备份 = 拷 `data\`。
- 与便携版（`lab\releases\portable\AsterAI-DEMO`）**同一形状** → 运行区可以直接变成发布包，发布包也能当运行区用，少一套心智模型。
- `engine\` 留在最外层（它太大、且换大脑时只动它）。

## 技术可行性（已核对代码）

- `APP_DIR` = `agent_gui.py` 所在目录 → 移到 `app\` 后就是 `app\`。
- `HOME_DIR` = `ASTER_HOME` → `data\`；`soul/memory/db/training_data/agent.log` 全部跟着走。
- `_app_root()`：`ASTER_HOME\mods` 不存在时回落 `APP_DIR` → `app\mods` 能被找到。
- 引擎：`ASTER_ENGINE_DIR=engine` 显式给出，不受影响。
- 路径全相对 → `verify_runtime` 的「[便携] ✅ soul 里没有绝对路径」应继续通过。

## 执行步骤（需批准后做）

1. 确认应用与引擎都已退出（现在已退出）。
2. `app\`、`data\`、`仓库\` 建好；用 `move`（同卷秒级），**不复制**。
3. 逐项搬：
   - 程序 → `app\`；数据 → `data\`；`git-code` → `仓库\git-code`（红区，单独确认）。
   - `_backups\` 留根目录；`.testtmp\` 直接删（可再生物）。
4. 生成 `启动.bat`（ASCII 提示 + CRLF，与便携版同一套写法）。
5. 验证（全部只读/本地）：
   - `app\tools\verify_runtime.py --home data --engine engine`
   - `cd app; python -B -m unittest discover -s tests`（616 例）
   - `app\tools\bm_report.py --home data --engine engine` → 「✅ 121-BM 完整」
   - 双击 `启动.bat` 真跑一轮（引擎就绪 + 预热 + 一句问答）
6. 文档：`README.md` 顶部加一段「目录结构」；`AGENTS.md` 记「运行区三层，红区在 仓库\git-code」。

## 风险与对策

| 风险 | 对策 |
|---|---|
| 应用正在跑 → 移动失败/数据损坏 | 执行前 `Get-Process pythonw,llama-server` 必须为 0 |
| `git-code` 是红区 | 默认**不动**，留在根目录；要动单独批准 |
| 工具脚本里的相对路径错 | 先只搬不改脚本；验证测试全绿后再改脚本（`tools/*.py` 用 `ROOT=parent(tools)`，搬进 `app\` 后 ROOT=app，语义自然正确） |
| 用户桌面快捷方式 / 已有快捷方式失效 | `启动.bat` 放根目录，路径不变；快捷方式仍指向根目录 |
| 回滚 | 移动前写一份 `_backups\layout-20261125\move-log.txt`（源→目标），可逐条移回 |

## 不做的事

- 不删 `engine\` 里任何模型（两份都在：3.5B 与 legacy Qwen）。
- 不动 `data\` 里任何数据内容（只挪位置）。
- 不动 `git-code`（红区）。
- 不重打 dist、不推 gitee（另行批准）。

## 预估

- 时间：移动 ~1 分钟（同卷 rename），验证 ~5 分钟（含一次真机启动）。
- 花费：¥0（全本地），会话约 ¥0.2。
