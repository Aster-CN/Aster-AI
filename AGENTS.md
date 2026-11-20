# 编码代理约定（Aster AI）

本文件给在本仓库工作的编码代理（包括 DSH Agent）看。

## 一、工作区优先，实机需申请

1. **先在仓库工作区改并验证**：代码、数据、文档的改动都落在本仓库，先跑测试；需要真实引擎时用 `tools/aster_dev.py` 在 home 副本上验。
2. **确认稳定后再申请同步**：同步到运行区 `D:\Aster_AI\Aster_AI-code` 属于写实机，必须先向用户申请，并说明改了什么、验证结果、回滚方式。
3. **红区 `git-code`**：`D:\Aster_AI\Aster_AI-code\git-code` 是发布镜像，任何操作（删除、检出、重打包、推送）都要单独申请，获得批准前一律不动。

## 二、测试与本地验证

- 全量：`python -m unittest discover -s tests`（从仓库根目录跑，**不要加 `-t .`**）。
- 真实引擎：`python -B tools/aster_dev.py --home '<已存在的 home 副本>' --msg "..." --real --trace`。
- 临时目录放 `.testtmp/<uuid>/` 并自己 `os.makedirs`：`tempfile.mkdtemp` 在 Windows 上会建出"仅所有者"目录，sqlite 打不开。
- 新增行为要带测试；GUI 冒烟用 `tests/smoke_gui.py`。

## 三、署名

- 第一署名（理论开发者 / AsterAI 之父）：**Aster-ded（Aster）**
- 第二署名（代码开发支持）：**DSH Agent**
- 详见 [`AUTHORS.md`](AUTHORS.md)。两个身份不合并、不互相替代。

## 四、本地模型与花费

- 默认本地后端（`local`）验证不花钱；`hybrid` 会调用云端精修，验证时控制条数。
- 演示/验证用的 home 副本把 `active_backend` 改成 `local`，避免意外云端开销。
