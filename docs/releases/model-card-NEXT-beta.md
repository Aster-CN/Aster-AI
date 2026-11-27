# Aster 3.5B · NEXT-beta（Q4_K_M）

AsterAI 的第一代**自举**大脑：不是拿通用底座直接微调，而是由 Aster 自己的训练飞轮
（`tools/selfboot.py`：harvest → build → train → gguf → eval → gate）训出来的第一代模型。

## 基本信息

| 项 | 值 |
|---|---|
| 名称 | Aster 3.5B · powered by Aster NEXT-beta |
| 版本 | `0.1.0-next` |
| 架构 | 41 层（SOLAR 式层复制 36→41 后再训），约 3.47B 参数 |
| 量化 | GGUF · Q4_K_M |
| 文件 | `aster-3b-next-beta.q4_K_M.gguf` |
| 大小 | 2,164,641,696 字节（2064.36 MB） |
| SHA256 | `3B2399F85289332226A32A6940CB7330E7930F8A84008123722A0188CBCAD4B2` |
| 底座血统 | Qwen2.5-3B 系（层复制扩到 41 层后继续训练） |
| 语言 | 中文为主，英文可用（`mods/lang` 会在英文回合换英文 system） |
| 许可 | 跟随 AsterAI 主体：MIT（个人使用与二次开发免费） |

## 怎么用

它是 **AsterAI 的内嵌大脑**，不是通用聊天模型的替代品。正确用法是把文件放进运行区：

```
<运行区>\models\aster-3b-next-beta.q4_K_M.gguf      ← 推荐（与 engine\ 平级）
<运行区>\engine\models\aster-3b-next-beta.q4_K_M.gguf   ← 老布局也认
```

然后 `llama-server`（放 `<运行区>\engine\`）由 AsterAI 自己拉起，参数由档位决定
（`full/small/igpu/low/mobile`，例如 full：`ctx=8192 ngl=99 -ngl 99 --cache-reuse 256`）。

直接用 llama.cpp 也能跑：

```bash
llama-server -m aster-3b-next-beta.q4_K_M.gguf -c 4096 -ngl 99 --port 8080
```

## 训练与评测（如实写）

- 数据：AsterAI 自己的对话与人设语料（`training_data.jsonl` 清洗后的合格子集 + 冻结锚点），
  外加云端教师合成的少量样本；不使用用户的私密内容导出。
- 门禁：60 题 tail 集 + **20 条冻结对照集**；blood1 阶段 tail 0 / 对照集 0（即不背题也能过）。
- 已知短板：**人称、自我模型、记性（内部评测 4/10）、通用知识**明显弱于云端；
  擅长的是「语气与人格稳定、不出戏、离线可用」。
- 量化损失：Q4_K_M 相比 fp16 有可感知的知识损失，换来 2.16 GB 的可分发体积。

## 引用

```
Aster 3.5B NEXT-beta (AsterAI v1.0.6 内置大脑)
理论开发者：Aster-ded（Aster）· 代码开发支持：DSH Agent
```
