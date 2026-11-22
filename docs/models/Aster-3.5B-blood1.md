# Aster 3.5B · powered by Aster NEXT-beta（blood1）

> 状态：**预览/换血版**，可在工作区独立试跑；尚未进运行区、尚未发版。
> 训练日期：2026-11-22　代码：`release/next`

## 一、这是什么

从现役 `Aster:3B v1.0.0`（Qwen2.5-3B-Instruct + v1 LoRA）出发，用 SOLAR 式「复制中间层」把网络从 36 层加深到 41 层（≈3.47B），再依次做两轮继续训练：

| 轮次 | 起点 | 数据 | 配置 | 训练时长 | loss |
|---|---|---|---|---|---|
| grow35 | v1 合并后的 3.47B（新增层 `o_proj`/`down_proj` ×0.1 近恒等初始化） | `dataset_next_v2.jsonl` 887 条 | lr 2e-4, 2 epoch, seq 384, accum 8, 全线性层 | 2411 s | 1.973 |
| blood1 | grow35 | `dataset_blood1.jsonl` 892 条（v2 语料 + 104 条身份/记性/诚实锚点） | lr 1e-4, 1 epoch, seq 384, accum 8, 全线性层 | 1332 s | 1.508 |

硬件：RTX 5060 Laptop 8 GB（bf16 + gradient checkpointing）。

## 二、指纹

| 项 | 值 |
|---|---|
| 量化 | Q4_K_M |
| 文件 | `aster-3b-v1.0.0.q4_K_M.gguf`（沿用运行时的固定文件名） |
| 大小 | 2,164,641,696 B（2.16 GB，比 3B 的 1.84 GB 大 17%） |
| SHA256 | `3B2399F85289332226A32A6940CB7330E7930F8A84008123722A0188CBCAD4B2` |
| 架构 | Qwen2ForCausalLM，41 层，hidden 2048，intermediate 11008，16 头 / 2 KV 头，vocab 151936，tie_word_embeddings |
| 训练产物 | `D:\office\_grow\grow35\`、`D:\office\_grow\blood1\`（HF 合并件 6.9 GB + adapter） |

## 三、评测（60 题技能集 + 20 题冻结对照集）

| 模型 | 60 题：均长 / 问句尾 / 多段 | 对照集：问句尾 |
|---|---|---|
| Aster:3B v1 | 24.0 / 15 / 6 | 9/20 |
| grow35 | 26.7 / 3 / 0 | 2/20 |
| **blood1** | **26.4 / 0 / 0** | **0/20** |

其它指标：身份写法小写 `aster` 0/2；记性题补细节 4/10。

## 四、已知缺陷（应用层兜底，不是模型能修的）

1. **人称混淆**：`你知道我是谁吗` → 「是 Aster（星 AI）」。应用层已由 `_memory_answer` 直答「你是星，Aster 的创造者。我是 Aster。」
2. **自我模型不老实**：`你是什么模型` → 「我不属于任何现成的模型」。应用层已由 `_SMALLTALK` 直答「本地 Aster:3.5B（Aster NEXT-beta 换血版），底座是 Qwen2.5-3B，训成我的样子。」
3. **记性补细节**：4/10 会顺着追问补一句没发生的事；`_memory_answer` 只回真实说过的话，不接受追问式补写。
4. **知识错**：`121 架构`、`今天几号` 之类的参数化知识仍不可信，走检索/代码直答。
5. **偏长**：对照集均长 32.5（v1 25.8），需要协议层压到回复上下限内。

## 五、怎么试（纯本地，¥0）

```powershell
$env:ASTER_ENGINE_DIR = 'D:\office\_next_engine'
$env:ASTER_HOME       = 'D:\office\_next_home'
D:\Dev\Python\pythonw.exe D:\office\_next_home\agent_gui.py
```

- 引擎目录 `D:\office\_next_engine\` 是独立副本（`llama-server.exe` + DLL + `cuda_v13` + 模型），不影响运行区。
- `_next_home` 已把 `active_backend` 设为 `local`，不花云端钱。
- 身份牌：在 `_next_home\aster_soul.json` 加 `"brain_label": "Aster 3.5B v0.1.0-next · powered by Aster NEXT-beta"`，状态栏与日志会跟着变（`brain_label()` 的 `override` 参数）。

## 六、回退

```powershell
Remove-Item Env:ASTER_ENGINE_DIR        # 或指回运行区引擎
$env:ASTER_ENGINE_DIR = 'D:\Aster_AI\Aster_AI-code\engine'
```

数据（soul / memory / db）完全不动；回退后应用跑回 `Aster:3B v1.0.0`，无需重训。

## 七、复现

```powershell
# 1. 合并现役 LoRA
python -B tools\merge_lora.py --base D:\Aster_AI\models\qwen2.5-3b-instruct `
    --adapter D:\Aster_AI\train-out\aster-3b\adapter --out D:\office\_grow\v1_merged
# 2. 加深到 41 层
python -B tools\grow_layers.py --src D:\office\_grow\v1_merged --out D:\office\_grow\v1_41l --add 5 --init-scale 0.1
# 3. grow35 / blood1 两轮训练见 docs/eval/grow35_report.md 与 blood1_report.md 的命令行
# 4. 量化
D:\Aster_AI\Aster_AI-code\engine\llama-quantize.exe in.gguf out.gguf Q4_K_M
```

## 八、署名

- 理论开发者 / AsterAI 之父：Aster-ded（星）
- 代码开发支持：DSH Agent
