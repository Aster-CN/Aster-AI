# 0003 · 将 v1.2 理论文档定为暂行理论办法

- 日期：2026-12-06
- 状态：已生效（暂行）
- 决定人：Aster-ded（Aster）
- 记录：DSH Agent

## 背景

`docs/architecture/AsterAI-Agent-NEXT-Me-理论-2026-12-06-v1.2.docx` 经 Aster 审核通过，并要求「确认 1.2 版本数据无误后定为暂行理论办法」。

## 数据核验（2026-12-06）

| 核验项 | 来源 | 结果 |
|---|---|---|
| SEED 架构 41 层 / 2048 / 11008 / 16 头 / 2 KV / tie=True | `_train/SEED/aster-41l/config.json` | 一致 |
| comp1 Q6 体积 2.66 GiB | `_train/compare/nextme-beta02-comp1.q6_K.gguf`（2,854,404,000 B） | 一致 |
| 4B（up4b）49 层 / Q6 3.13 GiB | `_train/up4b/config.json`、`up4b.q6_K.gguf`（3,360,396,576 B） | 一致 |
| base1 陪伴 31/36、通用 6/10 | `_train/eval/base1_companion.json`、`base1_general.json` | 一致 |
| comp1 陪伴 36/36、通用 7/10、121 6/14、G1 23.8 字 | `comp1_companion.json`、`comp1_general.json`、`121_comp1.json`、`comp1.json` | 一致 |
| mix50 陪伴 36/36、通用 8/10、G1 20.6 字 | `mix50_companion.json`、`mix50_general.json`、`mix50.json` | 一致 |
| up4b 陪伴 34/36、通用 9/10、121 4/14、G1 30.1 字 | `up4b_companion.json`、`up4b_general.json`、`121_up4b.json`、`up4b.json` | 一致 |
| comp1 合并时间 12-05、mix7030 12-06 | merged/config.json mtime | 一致 |
| 现役运行区模型 Q4 2.02 GiB | `D:\AsterAI\models\aster-3b-next-beta.q4_K_M.gguf` | 一致 |

修正项：base1 时间线改为 12-04–12-05、comp1 改为 12-05、mix7030 改为 12-06；3.47B/4B/4.5B 体积改为按 Q4/Q6 分列（原「Q4 约 2.6 GB」偏大）。

## 决定

1. `AsterAI-Agent-NEXT-Me-理论-2026-12-06-v1.2.docx` 自 2026-12-06 起作为 **AsterAI 暂行理论办法**。
2. 暂行期内，工程实现、数据配比、训练配方、发版检查单以该文档为准；与旧文档冲突时，以该文档为准。
3. 文档中「十八、待审核的决策点」仍为待决事项；D1–D4 的推荐顺序已在正文给出，未决部分不阻塞执行。
4. 新版本发布时，本 ADR 标记为「被替代」，并在附录 B 记录替代关系。

## 影响

- 归档位置：`C:\Users\22685\Desktop\桌面文件整理\AsterAI-Agent-NEXT-Me-理论-2026-12-06-v1.2.docx`；仓库副本：`docs/architecture/`。
- 不涉及代码与运行区变更；运行区仍挂 v6，未动。
