# 公告

## 一、开源承诺

Aster AI 个人版本（Personal Edition）**永久开源免费**。

- 源码以 MIT License 发布；
- 个人使用、学习、修改、二次开发，不收取任何费用；
- 不设"个人版"与"商业版"的功能阉割，个人版即完整版。

## 二、测试版本声明

**当前所有版本（含 v1.0.3-beta）均为测试版本（Beta）。**

- 不承诺 API 稳定；
- 不承诺数据格式向后兼容；
- 不承诺生产环境可用；
- 升级可能导致旧 JSON/DB 不兼容，升级前请备份。

正式版（Stable）发布前，所有版本均标注 `beta`。

## 三、商业化授权

**任何商业化使用，须获得作者书面授权。**

"商业化使用"包括但不限于：

- 将 Aster AI 集成到付费产品或服务中；
- 以 Aster AI 为基础提供 SaaS 服务；
- 在企业内部部署并用于商业运营；
- 将 Aster AI 打包进硬件产品销售；
- 以 Aster AI 名义提供付费咨询、培训、定制开发。

**个人使用、学术研究、非营利项目，无需授权。**

授权申请：请通过仓库 Issue 或邮件联系作者，说明使用场景、规模、期限，作者将在 7 个工作日内回复。

## 四、免责声明

Aster AI 按"现状"提供，不提供任何明示或暗示的担保。作者不对使用 Aster AI 产生的任何直接或间接损失负责。

## 五、贡献

欢迎 Issue、PR、文档改进、训练数据分享。贡献即视为同意以 MIT License 授权你的贡献。

## 六、联系方式

- 主仓库：Gitee（见仓库地址）
- 镜像：GitHub（见仓库地址）
- 问题反馈：仓库 Issue
- 商业化授权：仓库 Issue 标题注明 `[商业化授权]`

## 七、开源资产清单

Aster AI 开源的是**框架层**，不是模型层。以下资产完整开源，以 MIT License 发布：

**代码**：`agent_gui.py` / `train_aster.py` / `build.spec` / `mods/*`（含示例 MOD `net_read`）

**依赖**：`requirements.txt` / `requirements-train.txt`

**文档**：`README.md` / `NOTICE.md` / `LICENSE` / `CHANGELOG.md` / `docs/*`

**产物**：`AsterAI.exe`（Release Assets）

**不包含**：Qwen 模型权重、DeepSeek API、Ollama、llama.cpp、Unsloth 等第三方资产。用户自行获取和配置。

**用户数据**（`aster_soul.json` / `aster_memory.json` / `aster_cloud.db` / `agent.log` / `training_data.jsonl` / `aster_gguf/`）不属于开源资产，由用户私有，`.gitignore` 已排除。

## 八、署名

- **第一署名 · 理论开发者 / AsterAI 之父**：Aster-ded（Aster）—— 提出 121-BM 架构与路线图，定义 Aster 的身份与灵魂；
- **第二署名 · 代码开发支持**：DSH Agent —— 以 DeepSeek Harness coding agent 身份参与工程实现（本地 3B 磨合、混合模式、记忆检索、MOD 联网、回归测试等）。

两个身份不互相替代。完整说明见 [`AUTHORS.md`](AUTHORS.md)。
