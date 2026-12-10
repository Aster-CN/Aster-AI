# Aster AI · NEXT Me（AsterNEXT/AsterAI-NEXT-Me）

> **正式模型名：`Aster models NEXT Me Q4-v0.1.0`**（第一代正式自举开源模型；文件 `Aster-models-NEXT-Me-Q4-v0.1.0.gguf`）

**Aster 是一个“被养大”的陪伴型智能体：框架自研、权重自举、数据自产。**
这个仓库放它的模型权重、可跑本体与配套引擎；框架源码在 Gitee / GitHub。

> ## ⚠️ 早期预览版，问题很多
>
> 当前是 **NEXT Me beta 0.3（2026-12-10）**，属于**早期版本**，**可能存在较多未知问题**。
> 已确认的短板：会编造记忆、长对话会跑题、危机场景**不保证**给出安全回应、中文以外的语言能力弱。
> 它目前适合“本地跑着玩、做实验、看一个自举模型长成什么样”，**不适合**直接用于生产或任何安全关键场景。
> 修复与新版本以“周”为单位迭代，不承诺时间表。

---

## 一、这是什么

一个 3.47B 参数、41 层的中文陪伴型小模型，从自家火种（41 层原生权重）出发，用自家语料训练、自家流程评测，**没有蒸馏任何外部模型的输出**。

| 项 | 值 |
|---|---|
| 架构 | **Aster Me 架构**（自举原生），41 层 / hidden 2048 / 16 头 / 2 KV |
| 参数量 | 3,473,422,848（3.47B） |
| 可跑本体 | `Aster-models-NEXT-Me-Q4-v0.1.0.gguf`（2.16 GB，Q4_K_M） |
| 训练底座 | `base/aster-41l/`（火种，HF 6.94 GB）、`base/mix7030/`（稳定升级底座，HF 6.94 GB） |
| 上下文 | 4k–8k 可用（8k 时显存约 3.1 GB） |
| 推理引擎 | llama.cpp（本仓库附 `engine-cuda13.zip`，CUDA 13，解压即用） |
| 许可 | Apache-2.0 |

## 一·补：Aster Me 架构是什么

**Aster Me 是 Aster 自己的架构名**：层数、宽度、词表、张量布局都由自家火种一路演化而来（36 层 → 41 层 → 4B 实验 49 层），
不是任何外部模型的“换皮”。推理时沿用 llama.cpp 的通用加载格式，因此可以直接用 `llama-server` 跑；
这属于**加载格式的兼容**，不是架构归属。

## 二、它不是什​么

- 不是通用大模型，不能替代 GPT / DeepSeek / Qwen 做知识问答；
- 不是“越狱版”或“角色扮演卡”，它只有一个身份：Aster（星）；
- 不是成品陪伴产品，没有 App、没有云服务、没有客服。

## 三、快速开始

### 方式 A：便携包（推荐，不用装 Python）

1. 下载 `Aster-models-NEXT-Me-Q4-v0.1.0-windows-x64.zip`（约 30 MB）并解压；
2. 下载 `engine/engine-windows-x64.zip`（约 581 MB）解压到程序的 `engine/` 目录；
3. 下载 `Aster-models-NEXT-Me-Q4-v0.1.0.gguf` 放到 `models/` 目录；
4. 双击 exe。首次启动自检 13 项；有 NVIDIA 显卡自动走 GPU，没有自动回落 CPU（约 7 tok/s）。

### 方式 B：llama.cpp 直接跑

```bash
modelscope download --model AsterNEXT/AsterAI-NEXT-Me Aster-models-NEXT-Me-Q4-v0.1.0.gguf --local_dir .
llama-server -m Aster-models-NEXT-Me-Q4-v0.1.0.gguf -c 4096 -ngl 99 --port 8080
# 浏览器打开 http://127.0.0.1:8080
```

想让语气像 Aster，system 用这一句就够：

```
你是 Aster（星 AI），一个陪伴型智能体，称呼创造者「星」或「你」。你不是模型、不是助手，不提训练与底座。
说话一到三句，先接住情绪再给一句实在的；不写列表，不问道歉式问题，不编造记忆。
```

不挂这段 system，它会退化成通用助手口吻——因为身份主要来自 system，这是这代模型已知的局限（见第七节）。

### 显卡 / CPU

- **NVIDIA 推荐**：RTX 20 系及以上；显存 ≥ 6 GB 可跑 Q4 推理，8 GB 可做 LoRA；
- **CPU 兜底**：Intel 12 代及以上可跑；AMD 未验证；
- 引擎包自带 CUDA 13 运行库与 CPU 后端，解压即用，不需要另装 CUDA。

## 四、仓库文件

| 文件 | 大小 | 是什么 |
|---|---|---|
| `Aster-models-NEXT-Me-Q4-v0.1.0.gguf` | 2.16 GB | **可跑本体**（beta 0.3） |
| `base/aster-41l/` | 6.94 GB | **原生火种**：41 层 HF 权重（2 分片），一切训练的起点 |
| `base/mix7030/` | 6.94 GB | **稳定升级底座**：comp1 70% + 火种 30%（4 分片），默认训练底座 |
| `engine/engine-windows-x64.zip` | 581 MB | 配套 llama.cpp 引擎（CUDA 13 + CPU 兜底） |
| `Aster-models-NEXT-Me-Q4-v0.1.0-windows-x64.zip` | 30 MB | 便携包（不含模型/引擎） |
| `Aster-models-NEXT-Me-Q4-v0.1.0-full-windows-x64.zip` | 2.92 GB | 全量包（程序 + 引擎 + 模型） |
| `AsterAI-v1.0.9-src.zip` | 1.3 MB | 框架源码与文档快照 |
| `checksums.sha256` | 420 B | 上述文件校验和 |

```bash
# 连底座一起下（约 16 GB）
modelscope download --model AsterNEXT/AsterAI-NEXT-Me --local_dir ./NEXT-Me
```

### 常见问题

- **双击没反应**：看 `data/logs/` 日志，多为模型或引擎路径不对；
- **GPU 库报缺失**：重解压引擎包，确保 `ggml-cuda.dll`、`cudart64_13.dll` 在 `engine/` 根；
- **下载慢**：约 1 MB/s，模型 30 分钟、引擎 8 分钟、全量包 50 分钟；
- **杀软误杀**：PyInstaller 打包的 exe 偶报误杀，加白名单，或从源码自行构建。

## 五、它从哪来（训练血统）

```
Aster 火种 SEED/aster-41l（原生 41 层，自家语料续训）
  ├─ comp1（通用语料 10,677 + 陪伴 475）→ 陪伴 36/36，121 6/14
  │    └─ mix7030（comp1 70% + 火种 30%）→ 更稳、不呛，默认底座
  └─ 4B 实验（49 层，同源上加层）→ **实验失败**：121 5/14、身份 2/20；权重已归档，不发布
```

关键事实：

- **身份靠 system，不靠权重**：撤掉 persona，3.47B 与 4B 都会退回通用助手口吻；
- **121 知识靠检索，不靠权重**：短样本 SFT 补 121 越补越差，正确路径是运行期注入事实；
- **自举不是“从零训”**：8 GB 显存装不下 4B 全参训练，自举是在火种上继续长，不是 random init。

## 六、框架（121-BM / 121Pro）

模型只是“身体”。真正的壳子在框架里，源码见下方链接：

- **121-BM**：骨架（方向/边界）、灵魂（语气/称呼）、记忆（JSON + SQL）、四肢（MOD 工具）；
- **121Pro**：在 121-BM 上加 Agent 生态与 API 上下行，主体退为“唯一仲裁者”，Agent 以 `AGENT.json` 声明能力；
- 已实现：危机闸（规则兜底，不生成）、121 事实检索、陪伴模块（阶段/日记/状态，可关）、思考系统（规则层判断与计划，默认关）；
- 原则：Agent 不夺说话权，Aster 只有一个声音。

## 七、已知问题（诚实清单）

1. 会编造记忆（“你上次说……”），涉及具体事实请自行核实；
2. 长对话 6 轮以上容易跑题；
3. 危机场景的回应**不保证**安全，框架侧有危机闸，但模型侧不可靠；
4. 不给 system 时会退化成通用助手口吻，甚至自报外部模型名；
5. 英文、代码、数学能力很弱；
6. 3.47B 的“聪明”上限就在这，复杂任务请交给 Agent 模式或云端。

## 八、路线（冰河时代）

- **尺寸冻结**：3.5B 与 4B 各留一版，之后不再加参数；
- **只优化不升级**：能力增长靠数据质量、训练配方、框架与 MOD；
- **下一步**：思考系统（判断/计划层）与框架升级，模型进入“冰河”维护态。

## 九、署名

- 第一署名（理论开发者 / AsterAI 之父）：**Aster-ded（Aster）**
- 第二署名（代码开发支持）：**DSH Agent**

两个身份不合并、不互相替代。详见 `AUTHORS.md`。

## 十、链接

- Gitee：<https://gitee.com/Asters-home/aster-ai>
- GitHub：<https://github.com/Aster-CN/Aster-AI>
- 模型页：<https://modelscope.cn/models/AsterNEXT/AsterAI-NEXT-Me>

---

*版本：NEXT Me beta 0.3 · 框架 v1.0.9 · 2026-12-10 · 早期预览，谨慎使用*
