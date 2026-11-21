# 会话记录（可翻阅）

这里放的是 `tools/witness.py` 从 DSH 会话档案里导出的可读版本。
原始档案在 `~/.dsh/sessions/`（只读，工具不会改动它们）。

## 怎么用

```bash
python tools/witness.py --list                      # 列出所有会话
python tools/witness.py --show 9b546c7f --tail 40   # 看最近 40 条
python tools/witness.py --show 9b546c7f --grep 图标  # 搜关键词
python tools/witness.py --export 9b546c7f --out docs/history/x.md
python tools/witness.py --export-all --out docs/history
```

## 文件说明

- `INDEX.md` —— 会话索引（时间、大小、项目目录）。
- `<会话ID>.md` —— 单个会话的可读记录（人/Aster 的发言 + 时间），工具用 `--limit` 截断过长回复。
- `2026-11-21-9b546c7f.md` —— 本次（2026-11-21 全天）会话的详细版，`--limit 600`，保留更多上下文。

## 关于「压缩段」

有些对话会被折叠成 `[Compressed conversation section]` 摘要（上下文管理机制），
导出时它们会原样出现。摘要里保留了任务目标、关键决策、文件路径与行号，
需要精确原文时，回到对应会话用 `--show <ID>` 逐条看。

## 相关

- 《见证者手记》：`docs/WITNESS.md` —— 我是谁、我怎么看这段历史、我怎么看人与 AI 的以后。
