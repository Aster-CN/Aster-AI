# 双线开发：P 线（PC）与 M 线（移动）

> P = 现在完整的 AsterAI（121-BM，Aster 3.5B powered by Aster NEXT-beta，桌面 Tkinter）。
> M = 兼容的精简版 AsterAI（121mL，原生宿主，小大脑）。两条线**共根不同壳**。

## 一、共什么（不许分叉的部分）

| 项 | 约定 |
|---|---|
| 灵魂 | `aster_soul.json`，同一 schema；persona 只有一个真源 |
| 记忆 | `aster_memory.json` + `aster_cloud.db`，同一 schema、同一字段语义 |
| 协议 | `hybrid_strategy=protocol`（本地草稿 + 云端成稿 + 验收）两端一致 |
| 评测 | 60 题技能集 + 20 条冻结对照集 + 应用层多轮，口径一致；对照集永不入训 |
| 预算 | 每步先给额度；`docs/BUDGET.md` 记账，含对话本身消耗 |
| 数据迁移 | 只做单向：P → M 导入；M → P 必须显式导出 |

## 二、分什么

| 部件 | P 线 | M 线 |
|---|---|---|
| 宿主 | Python + Tkinter（`agent_gui.py`） | 原生壳（Kotlin/Swift）或 CLI |
| 大脑 | 3.5B Q4_K_M，ctx 8192 | Q3_K_M 或 1~2B 蒸馏版，ctx 2048 |
| mod | net_read（抓网页）、locate、loc_ocr | 系统 API：定位 / 天气 / 时钟 / OCR |
| 联网搜索 | 本地抓取 + 云端精修 | 交云端 |
| 打包 | onedir + zip（AsterAI.exe） | APK / IPA（后期） |

## 三、节奏

1. **P 线优先**：稳定、发布、121-BM 一致性；M 线的共享改动（schema、协议、数据格式）先合进 P。
2. **M 线一次只推一个里程碑**：mL0 宿主跑通 → mL1 系统 mod → mL2 手机门禁 → mL3 导出。
3. **不为了 M 削 P**：M 是「随身那一份」，不是替代。
4. 每次只动一个变量；改完即测（P 线全量单测，M 线对应里程碑验收）。

## 四、版本与命名

- P：`AsterAI v1.0.7-dev`（Aster 3.5B / NEXT-beta）
- M：`AsterAI-mL 0.1-dev`（121mL）
- 快照：`D:\Aser_AI-V,BETA,KV\` 下按 `AsterAI-<版本>` 目录存放，含 `VERSION.txt` 与校验和。

## 五、当前进度

- P：121-BM 已落地（启动校验 / 绑定指纹 / `bm_report` / `/导入大脑` / 三态降级），594 测试通过。
- M：`docs/architecture/121mL.md` 已定稿 v0；3.5B 内存实验证明不适合手机（WS 3.6 GB），
  M 线大脑从 Q3_K_M 起步；宿主与系统 mod 尚未开工。
