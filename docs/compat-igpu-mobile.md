# 核显 / 无显卡 / 移动端兼容说明

目标：同一份代码、同一份 121-BM 数据，在**核显**和**手机**上也能用——不是「能启动」，
而是「能对话、知道慢在哪、有退路」。

## 一、档位是怎么选的

启动时自动探测，也可以用 `ASTER_PROFILE` 强制指定：

| 档位 | 自动判定 | 上下文 | `-ngl` | 批 | 输出上限 | 线程 |
|---|---|---|---|---|---|---|
| `full` | NVIDIA 显存 ≥ 5000 MB | 8192 | 99 | 512/256 | 512 | — |
| `small` | 有 NVIDIA，显存 < 5000 MB | 4096 | 18（部分卸载） | 256/128 | 320 | — |
| `igpu` | 无 NVIDIA，内存 > 8 GB | 4096 | 0 | 256/128 | 256 | 核数/2 |
| `low` | 无 NVIDIA，内存 ≤ 8 GB | 2048 | 0 | 128/128 | 192 | 核数/2 |
| `mobile` | 手动 `ASTER_PROFILE=mobile` | 2048 | 0 | 128/64 | 128 | 核数/2 |

- 判据：`nvidia-smi --query-gpu=memory.total` 取显存（多卡取最大）；`GlobalMemoryStatusEx` 取物理内存。
- 覆盖顺序：**环境变量 > 档位默认**。可单独调 `ASTER_CTX` / `ASTER_BATCH` / `ASTER_UBATCH` /
  `ASTER_MAX_TOKENS` / `ASTER_THREADS` / `ASTER_KV_RAM=0|1`；`ASTER_PROFILE=auto` 等于不指定。
- `igpu` / `low` / `mobile` 三档都走**精简 system**（`COMPACT_SYSTEM=True`，去掉语气示例、约束压到最短）
  和历史 1 轮；核显档位自动带 `-nkvo`（KV 放内存）、`--cache-reuse 256`（复用 system 前缀）。
- `/大脑` 命令和 `tools/bm_report.py` 都会显示当前档位，日志里固定有一行
  `硬件档位 igpu（无独显，内存 16 GB）ctx=4096 ngl=0 b=256 ub=128 t=12`。

## 二、实测（本机 RTX 5060 Laptop 8 GB + i7 级 CPU）

| 场景 | 结果 |
|---|---|
| 独显 full 档 | 显存 2980 MiB，引擎 3 s 就绪，回答 1~3 s |
| 核显/CPU 档，短 prompt（10 token） | 引擎 **3.7 s** 就绪，生成 16 token **1.2 s** |
| 核显/CPU 档，纯 CPU 3B 参考（早前实测） | prompt 处理 **1.39 tok/s**，生成 **12.6 tok/s** |

**同机三连问，两档位对照**（同一个 `_next_home`、同一批话术、真引擎）：

| 档位 | 第 1 句（含冷启动） | 第 2 句 | 第 3 句 |
|---|---|---|---|
| 独显 `full` | 42.9 s | 0.18 s | 0.34 s |
| **核显 `igpu`（纯 CPU）** | **29.4 s** | **1.00 s** | **1.34 s** |

结论比预想好：**第一句的耗时主要是引擎冷启动，不是 prefill**；进入稳态后核显约 1 秒一句，
和独显的 0.2~0.3 秒是「能不能忍」的差别，不是「能不能用」的差别。
三句回答：`我在这里。今天没别的事了。` / `我在等你说话。` / `我这会儿在等你说完。`
——偏平、爱绕回「等你说话」，这是 3.5B 在 CPU 上的真实水位，不美化。

### 慢在哪：prompt 一长就露馅

上面的快，是因为核显档自动用了**精简 system（约 250 字）+ 历史 1 轮 + prompt_chars≈63**。
一旦记忆与历史变长（真实长会话、带外部资料），prompt 到 600~900 token 时，
按早前测到的 1.2~1.4 tok/s，**第一句会到 7~12 分钟**。所以：

- 短句、连续对话：可以用（实测 1 秒级）；
- 长记忆、带资料、长文：不要指望本地，切云端或缩上下文。

### 三条缓解路径（按性价比排序）

1. **切云端**：设置里填 key，档位不变，本地只做兜底。这是核显/手机用户最现实的选择。
2. **换更小的量化**：Q4_0（1.7 GB）/ Q3_K_M（1.4 GB）能少读盘、少占内存，prefill 略快；
   模型变小不会让 CPU 变快很多，但内存压力小、冷启动快。
3. **缩 prompt**：`ASTER_CTX=2048` + 精简 system（档位已自动）+ 历史只带 1 轮
   （`COMPACT_SYSTEM` 已自动）。

## 三、手机端

桌面端是 Tkinter，**不能直接跑在手机上**；能带走的是三样东西：

1. **GGUF 模型**（Q4_K_M 2.16 GB / Q4_0 1.7 GB / Q3_K_M 1.4 GB）；
2. **llama.cpp 引擎**（Android JNI / iOS Metal 各自编译，不需要 Python）；
3. **121-BM 的数据文件**（`aster_soul.json` / `aster_memory.json` / `aster_cloud.db`），
   格式与桌面完全一致，拷过去即可。

### mobile 档实测（本机模拟，不是手机）

用 `ASTER_PROFILE=mobile` 把手机旋钮套在真引擎上跑（探针：`lab\diag\probe_mobile.py`）：

| 指标 | 实测值 |
|---|---|
| 旋钮 | `ctx=2048`、`-ngl 0`、`-b 128`、`-ub 64`、`-t 12`、`max_tokens=128`、`-nkvo`、`--cache-reuse 256` |
| 精简 system | **90 字**（mobile/igpu/low 三档都走这版） |
| 引擎就绪 | **3.7 s** |
| 引擎常驻内存（RSS） | 加载后 **2,474 MB**，对话峰值 **2,529 MB** |
| 首句（含冷启动 + prefill） | **24.5 s** |
| 第 2、3 句 | **0.68 s / 0.89 s** |

三句回答：`我在呢，你话不多我也不多说。` / `我在等你说话呢。` / `我一直在等消息，没出去。`
——比 igpu 档更平，因为 system 被压到 90 字，能给的语气引导更少。

**内存结论（比预估更准）**：整机峰值 **约 2.5 GB**（模型 2.1 GB + KV ≈ 60 MB 放内存 + 进程）；
手机侧按「可用内存 ≥ 3 GB」规划比较稳，4 GB 机型可跑但要防系统杀后台。
扛不住就降到 **Q3_K_M（≈ 2 GB 峰值）**，代价是回答更平。

**数据可移植性已验证**：新建空目录、只拷进 `aster_soul.json` + `aster_memory.json` +
`aster_cloud.db` 三个文件，`tools\bm_report.py` 直接判「✅ 121-BM 完整」（persona 374 字、
对话 50 条、facts 116、pairs 1027、integrity=ok）。也就是说**手机端不需要桌面端的任何其他文件**。


## 四、验收清单（改这部分代码时照着跑）

一条命令跑完（探测 → 单测 → 编译 → 冻结 exe 冒烟）：

```bat
python -B tools\build_compat.py
python -B tools\build_compat.py --probe-only            :: 只看当前机器判成哪档
python -B tools\build_compat.py --probe-only --profile igpu
```

`build_compat.py` 会把冻结 exe 起一次，读它自己的 `agent.log`，确认「硬件档位」这一行还在——
档位逻辑只在源码里对是不够的，用户拿到的是 exe。

手工核对项：

- [ ] `python -B -m unittest tests.test_profiles` 全绿（18 例）；
- [ ] `python -B lab\diag\probe_igpu.py`：引擎 5 s 内就绪、能生成；
- [ ] 启动日志里有「硬件档位 …」且 `llama-server` 命令行含 `-ngl 0 -t N -nkvo --cache-reuse 256`；
- [ ] `tools/bm_report.py` 的 `[大脑 B]` 段显示档位；
- [ ] 核显档位下第一句会提示「首条要等一阵」，不假装很快。
