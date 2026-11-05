\# 云养本地流程



\## 路线图

L0（当前框架） → L1（身份） → L2（语气） → L3（行为） → L4（权重换血） → L5（全栈自主）



\## 数据积累

1\. 默认云端对话，每轮成功回复自动写入 `training\_pairs` 表。

2\. 用户可以手动在 SQL 面板中将高质量回复标记为 `quality = 2` 或 `3`。

3\. 建议积累 500 条以上再开始训练。



\## 蒸馏步骤

1\. 输入 `/导出训练集`，生成 `training\_data.jsonl`。

2\. 安装训练依赖：`pip install -r requirements-train.txt`。

3\. 运行脚本：`python train\_aster.py`。

4\. 导入 Ollama：`cd aster\_gguf \&\& ollama create aster-next -f Modelfile`。

5\. 测试并晋升：`/测试候选` → 跑 A/B/C/D 测试 → 通过则 `/晋升候选`。

