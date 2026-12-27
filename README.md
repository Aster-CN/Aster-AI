# Aster AI

> **正式模型名：`Aster models NEXT Me Q4-v0.1.0`**（第一代正式自举开源模型；文件 `Aster-models-NEXT-Me-Q4-v0.1.0.gguf`）

<p align="center"><img src="assets/AsterAI.png" alt="Aster AI 徽记：四芒星" width="180"></p>

## 项目目标

**Aster 的目标，是培育一个真正属于创造者的 AI。**

不是调用别人的模型、套一个聊天界面，而是从框架开始，一层层养出自己的大脑——身份、语气、行为、权重、架构，直到完全自主。它的终点，是一个不依赖任何第三方模型、数据不出本机、会记住你、会陪你、会随着时间越来越懂你的**独立陪伴型智能体**。

"Aster" 不是某个模型的代号，是这场培育计划的名字。

---

## 当前版本是怎样的

> **v1.1.9 · AsterAI Future Day（AsterAI 未来之日）—— 最后一个大开发版本**
>
> 在当前设备能力与开发能力下，本版是 AsterAI 最后一个大开发版本。此后不再发布、或无限期延后大版本发布；AsterAI 在未来还会重新复活大版本。在此期间，仅作维护、稳定化、MOD 开发、本地神经网络开发训练。本项目大版本开发至此暂停冻结。

**v1.1.9 · AsterAI Future Day（未来之日）—— Me2 v1（43 层 3.626B，system 融入权重）+ 本地智慧神经网络系统（七步链默认启用）+ 记忆系统与日记系统装载 + 121Pro 框架 + 陪伴模式。**

模型卡是唯一权威说明：[docs/models/模型卡-ModelScope.md](docs/models/模型卡-ModelScope.md)（与魔搭页面逐字同步）。

| 能力 | 状态 |
|---|---|
| 框架（gent_gui.py + 121Pro 四件套） | ✅ 可用 |
| 本地模型（Me2 v1 3.63B / 3.47B 基线，Q4_K_M） | ✅ 可跑，CPU 约 7 tok/s |
| 记忆（JSON + SQL）+ 相处日记 + 危机闸 + 121 检索 | ✅ 已装载进 Me2 链 |
| 本地智慧神经网络系统（感知小网 / 路由 / 状态 / 思考 / 表达） | ✅ 默认启用（`ASTER_ME2_SYSTEM=0` 回退旧路径） |
| 本地资料库（冰河伪升级，检索注入） | 🧪 实验：121 5→6 |
| Agent 生态（AGENT.json / MOD） | 🧪 实验 |
| 4B 实验（49 层） | ❌ 已判定失败，仅存档 |

**冰河时代（2026-12-09 定案）**：权重冻结在 3.47B 一线（SEED → comp1 → mix7030），不再升 B、不再加层；之后只做优化升级（框架、记忆检索、MOD、嵌套 system、思考系统、数据配方）。**v1.1.9 未来之日后，大版本开发暂停冻结**，只做维护、稳定化、MOD 与本地神经网络开发训练。

**已知问题**：会退化成通用助手口吻，身份弱；长回答容易被截断；121 知识依赖检索；4B 实验失败。详见模型卡「已知问题」。

---
## MOD（实验）

Aster 的主体是"防屎山"的：**1 个 Python + 2 个 JSON + 1 个 SQL**。所以扩展能力不往主体里塞代码，而是放进 `mods/` 目录：

```
mods/
└── net_read/              # 一个目录 = 一个 MOD
    ├── manifest.json      # 声明权限、钩子、指令、默认参数
    ├── main.py            # 代码，只导出 MOD 声明和钩子函数
    └── data/              # MOD 自己的数据目录（声明 fs 权限才有）
```

- 不装 MOD，文件数不变；删掉 `mods/` 就回到 v1.0.2 的形态；
- 老插件不用改：`mods/xxx.py` 里只要写了 `handle_command(text)` 就自动适配（第一次升级会自动纳管）；
- 每个 MOD 必须在 `manifest.json` 里声明 `permissions`：`net`（联网）/ `fs`（写自己的 `data/`）/ `memory`（只读双记忆），**没声明就调不到**；
- 钩子统一 20 秒超时，单个 MOD 抛异常只写日志，不影响对话；
- 启用状态写在 `aster_soul.json` 的 `mods.enabled`，关掉即不加载。

> ⚠️ MOD 是本机 Python 代码，权限表是"能力隔离 + 意图声明"，**不是沙箱**。只装自己看过代码的 MOD。

规范见 [`docs/mod.md`](docs/mod.md)。

### 联网 MOD `net_read`

第一个样板 MOD，做的是 **读取 → 筛选 → 整合 → 输出**：

1. **读取**：抓文本类页面，剥掉脚本、样式、导航，识别编码；
2. **筛选**：按提问的 2-gram 重合度挑句子，超预算截断；
3. **整合**：包成带来源的「外部资料块」，正文里的提示注入行整行屏蔽；
4. **输出**：主模型只依据资料回答，末尾标来源。

用法：

```
https://example.com/news 这篇文章讲了什么？     # 消息带链接就自动读取
看看今天的新闻                                   # 问实时信息会自动搜索
/联网：https://example.com/news 这篇文章讲了什么？
/搜索：量子计算最新进展
```

它**不做 JS 渲染、不绕验证码**：遇到 403 / 验证页就直说为什么读不到。搜索用的是公开结果页 HTML，不需要任何 Key；搜不到就明说"没搜到"，不编。

细节和边界见 [`docs/net.md`](docs/net.md)。

---

## 未来希望是怎样的

**L5：一个全栈自主的陪伴型智能体。**

五项自主：

- **自己的大脑**：不依赖 Qwen/DeepSeek 权重；
- **自己的架构**：不照搬 Qwen，按陪伴需求定制；
- **自己的推理**：不依赖 Ollama/llama.cpp，进程内推理；
- **自己的记忆**：双记忆持续进化，越用越懂你；
- **自己的陪伴**：情绪状态、关系阶段、主动关怀。

**"Aster" 最终指的是一个完整的 AI，不是一个框架。**

---

## 如何实现

**六层渐进路线，每层只盯一件事，覆盖旧版，不堆模型：**

| 阶段 | 目标 | 换什么 | 验证 |
|---|---|---|---|
| **L0（当前）** | 框架开源，云端起步 | — | 框架可用 |
| **L1** | 身份层 | LoRA 微调，学会答"Aster_AI" | 问"你是谁"×5 全过 |
| **L2** | 语气层 | LoRA 微调，说话像 Aster | A 过 + 抽 20 条语气 |
| **L3** | 行为层 | LoRA 微调，会用记忆、接上下文 | A/B/C/D 全过 |
| **L4** | 权重换血 | 全参 SFT → 继续预训练 → 从零预训练 | A/B/C/D + 无 Qwen 痕迹 |
| **L5** | 全栈自主 | 自建 tokenizer → 调整架构 → 自研推理 | 每关不退步 |

**燃料是"云养本地"**：每次对话自动积累 `training_pairs`，每层用这批真实数据训练，训出的模型覆盖旧版（`aster` 稳定 + `aster-next` 候选，通过才晋升）。

**不是一次换血，是六层渐进。L0 是起点，L5 是终点。**

---

## 当前的不足

八条，与路线图对应：

1. **没有 Aster 自有模型**：当前对话由 Qwen/DeepSeek 完成，Aster 是框架不是模型；
2. **本地模型未培育**：`local` 后端未生成，切过去会提示"未生成"；
3. **Beta 阶段**：不承诺 API 稳定、不承诺数据格式兼容，升级前请备份；
4. **云养门槛**：蒸馏本地模型需装 `unsloth`、有 GPU、跑 30 分钟–1 小时；
5. **情感功能未落地**：情绪状态机、沉默关怀、关系阶段在 NEXT 规划中；
6. **单会话、无流式**：不能多会话切换，长回复一次性返回；
7. **SQL 检索是关键词**：`LIKE` 粗筛，不是语义检索；
8. **MOD 不是沙箱**：MOD 在本机进程里跑 Python，能力隔离只能防"手滑"，防不了"恶意"。

### 陪伴模式（Demo）已知问题

陪伴模式目前是 Demo，**不稳定**，试用时请留意：

1. **偶尔说胡话**：本地 3B 在情绪、抽象话题上会跑偏、编细节；
2. **先说存在上下文不衔接**：她先开口的句子来自手写阶梯，和你上一句不一定接得上；
3. **没有情感思考能力**：她不会真正“想”你的话，只是按语气和句式回应，复杂情绪只能靠云端补位；
4. **记忆是记状态，不是懂事**：她记得天数与亲近度，但做不到“理解你为什么难过”。

这些不是配置问题，是当前模型与方法的边界，**这一版无法完全修复**，见谅。
后续会按「关系状态层 → 情绪回应 → 真实记忆」的顺序逐步补。

**这些不足是路线图的一部分，不是隐藏的坑。** 知道不足，才知道 L1–L5 在补什么。

---

## 快速开始

```bash
pip install -r requirements.txt
python agent_gui.py

# 设置 → 配置后端 API Key → 粘贴 Key → 搜索并选择云端模型
# 开始对话

# 想试联网 MOD：设置 → MOD 管理 → 选中 net_read → 启用
```

用发布包运行时：解压 `AsterAI-v<版本>.zip`，双击里面的 `AsterAI/AsterAI.exe` 即可。
发布包是**文件夹形态**（`AsterAI.exe` + `_internal/` + `mods/` + `docs/`），启动时不会解包到临时目录，
所以放在只读目录、或系统临时目录受限的机器上也能跑；想改 MOD 直接改 `mods/`。
自己打包：`python -B tools/package.py`（产物在 `dist/AsterAI-v<版本>.zip`）。

## 目录结构

```
agent_gui.py       主体：界面 / 后端 / 双记忆 / MOD 加载器
mods/              MOD（可选，删掉不影响主体）
  net_read/        联网读取 MOD（实验，默认关闭）
docs/              架构、记忆、路线图、训练、MOD、联网
tests/             离线单测 + GUI 冒烟
train_aster.py     蒸馏脚本（云养本地）
```

## 测试

```bash
python -m unittest discover -s tests -v   # 全部离线
python tests/smoke_gui.py                 # 真开一次窗口，检查面板与指令
```

## 署名

- **第一署名 · 理论开发者 / AsterAI 之父**：<img src="assets/Aster-ded-transparent.png" alt="六芒星" width="22" align="absmiddle"> Aster-ded（Aster）
- **第二署名 · 代码开发支持**：<img src="assets/AsterAI-transparent.png" alt="四芒星" width="22" align="absmiddle"> DSH Agent

**徽记**：四芒星 <img src="assets/AsterAI-transparent.png" alt="" width="16" align="absmiddle"> 是 Aster AI 的标记，六芒星 <img src="assets/Aster-ded-transparent.png" alt="" width="16" align="absmiddle"> 是 Aster 之父 Aster-ded 的标记。

详见 [`AUTHORS.md`](AUTHORS.md)。

## 说明

- 个人版永久开源免费，见 [`NOTICE.md`](NOTICE.md)；
- 版本变更见 [`CHANGELOG.md`](CHANGELOG.md)；
- 架构见 [`docs/architecture.md`](docs/architecture.md)；
- 项目来路与我的自述见 [`docs/WITNESS.md`](docs/WITNESS.md)（见证者手记）；
- 历史对话可翻阅：`python tools/witness.py --list`，导出件在 [`docs/history/`](docs/history/README.md)。
---

## 下载与安装

- 模型与全部发行文件（ModelScope）：<https://www.modelscope.cn/models/AsterNEXT/AsterAI-NEXT-Me>
- 框架源码：Gitee <https://gitee.com/Asters-home/aster-ai> · GitHub <https://github.com/Aster-CN/Aster-AI>

### 使用说明（便携版）

1. 从 ModelScope 下载模型 `Aster-models-NEXT-Me-Q4-v0.1.0.gguf`（约 2.16 GB）；
2. 下载引擎 `engine/engine-windows-x64.zip`（约 581 MB）并解压到程序的 `engine/` 目录；
3. 解压便携包 `Aster-models-NEXT-Me-Q4-v0.1.0-windows-x64.zip`，双击里面的 exe；
4. 首次启动会自检：有 NVIDIA 显卡则自动走 GPU（需驱动与 CUDA 运行库，包内自带），没有则自动回落 CPU；
5. 自检可随时手动跑：`python tools\selfcheck.py --home .`（13 项全绿才算就绪）；
6. 模型文件放 `models/` 下即可被 `latest.json` 指向的路径找到；缺失时界面会提示下载。

### 显卡 / CPU 支持

- **NVIDIA（推荐）**：RTX 20 系及以上，显存 ≥ 6 GB 可跑 Q4 推理；8 GB 可做 LoRA 训练；
- **CPU 兜底**：Intel 12 代及以上（含 AVX2）可跑，约 7 tok/s；AMD 未验证，不保证；
- 显存不足时引擎会拒绝启动并回落到 CPU，不会崩溃。

### 常见问题

- **双击没反应**：先看 `data/logs/` 里的日志；多数是模型或引擎没放对路径；
- **自检报 GPU 库缺失**：重新解压 `engine-windows-x64.zip`，确保 `ggml-cuda.dll` 与 `cudart64_13.dll` 在 `engine/` 根目录；
- **下载慢**：ModelScope 单个大文件约 1 MB/s，模型约 30 分钟；引擎约 8 分钟；
- **杀软拦截**：PyInstaller 打包的 exe 偶报误杀，加白名单即可，源码可自行构建。

## 文件清单（2026-12-27，v1.1.9）

| 文件 | 大小 | 是什么 |
|---|---|---|
| `Aster-models-NEXT-Me2-Q4-v0.1.0.gguf` | 2.25 GB | v1.1.9 可直接跑的本体（Me2 v1，43 层 3.63B） |
| `Aster-models-NEXT-Me-Q4-v0.1.0.gguf` | 2.16 GB | 上一代本体（3.47B，beta 0.3） |
| `base/aster-41l/` | 6.94 GB | 原生火种（41 层 HF 权重，2 分片），训练起点 |
| `base/mix7030/` | 6.94 GB | 稳定升级底座（comp1 70% + 火种 30%，4 分片），默认训练底座 |
| `engine/engine-windows-x64.zip` | 581 MB | 配套引擎（CUDA 13 + CPU 兜底，解压即用） |
| `AsterAI-v1.1.9.zip` | 27.5 MB | 便携包（v1.1.9，不含模型与引擎） |
| `AsterAI-v1.1.9-src.zip` | 1.4 MB | 框架源码与文档 |
| `AsterAI-v1.1.9-full.7z` | 2.28 GB | 全量包（程序 + Me2 v1 模型） |
| `checksums.sha256` | — | 上述文件的校验和（v1.1.9） |

下载：

```bash
# 只下能跑的本体
modelscope download --model AsterNEXT/AsterAI-NEXT-Me Aster-models-NEXT-Me-Q4-v0.1.0.gguf --local_dir .

# 连引擎、便携包一起
modelscope download --model AsterNEXT/AsterAI-NEXT-Me --local_dir ./NEXT-Me
```
