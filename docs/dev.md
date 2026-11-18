# 调试通道：`tools/aster_dev.py`

## 为什么要有它

MOD 出问题时，靠"看一眼界面、猜一下"效率很低。需要能：

- 复现一条消息走完的完整链路；
- 看清**哪个 MOD 接了手、钩子花了多久、注入了多少字**；
- 逐字检查最终 Prompt；
- **不烧模型额度**（默认把模型桩掉）。

这个工具就是给开发者和 AI 用的"无窗口驾驶座"。

## 三条命令

```bash
# 1) 体检：MOD 能否加载、兼容自检、当前配置快照
python tools/aster_dev.py --check

# 2) 跑一条（或多条）消息，看事件与回复
python tools/aster_dev.py --enable net_read,web_bridge \
    --msg "看看今天的新闻" --msg "北京天气" --msg "你好呀" --trace

# 3) 批量 + JSON，便于脚本判断
python tools/aster_dev.py --batch cases.json --json
```

常用参数：

| 参数 | 作用 |
|---|---|
| `--msg` | 一条消息，可重复 |
| `--batch FILE` | JSON：`["a","b"]` 或 `{"cases":[...]}` |
| `--check` | 只体检（配置 + MOD 加载 + 兼容自检） |
| `--enable/--disable` | 先启停指定 MOD，再跑 |
| `--trace` | 打印每个事件（钩子/接管/模型） |
| `--json` | 只输出 JSON（脚本用） |
| `--real` | 用真实模型（默认桩掉，**会调用后端、产生费用**） |
| `--dump-prompt FILE` | 把最后一次的 system + prompt 写到文件 |
| `--clone-home SRC` | 克隆真实运行目录再调试（见下） |

退出码：全部用例 `ok` 为 0，否则 1。

## 安全地接真实实例：`--clone-home`

直接对 `--home` 指向真实目录会改动它的 `aster_soul.json` / `agent.log`（启动即写）。所以调试正式实例时用克隆：

```bash
python tools/aster_dev.py --clone-home "D:\Aster_AI\Aster_AI-code" --check
```

- 复制：`aster_soul.json`、`aster_memory.json`、`aster_cloud.db`、`mods/`（含 `.legacy_seen.json`，排除 `__pycache__`）；
- 不复制：`git-code/`、`dist/`、`agent.log` 等无关文件；
- 克隆到仓库下 `.devhome/`（已 gitignore），**原件一个字节都不动**；
- 由于复制了 soul，后端/模型/Key 状态与真实一致；`--real` 会真的调用那个后端，注意额度。

## 事件长什么样

```json
{"kind": "early_reply", "mod": "web_bridge", "ms": 821, "chars": 512}
{"kind": "hook", "mod": "net_read", "hook": "before_prompt", "ms": 3402, "chars": 1180,
 "note": "🔎 已联网搜索…", "error": null}
{"kind": "model", "backend": "stub", "prompt_chars": 1330, "injected": true}
```

| 字段 | 含义 |
|---|---|
| `kind` | `early_reply`（兼容插件直接接管）/ `hook`（目录型 MOD 钩子）/ `model`（模型调用） |
| `mod` | 哪个 MOD；`-` 表示没有 MOD 出场 |
| `ms` | 这一段花了多久（定位慢在哪） |
| `chars` | 注入或回复的字数 |
| `injected` | 最终 Prompt 里有没有「外部资料」块 |
| `error` / `note` | MOD 返回的错误或状态提示 |

## 典型排障路径

| 现象 | 先看什么 |
|---|---|
| 问了新闻，Aster 说"看不到世界" | `--trace` 里有没有 `early_reply`/`hook`；若 `mod: "-"` 说明没触发（意图词不匹配） |
| 有钩子事件但回答跑偏 | `--dump-prompt` 看注入块内容与 system 里的使用说明 |
| 回答很慢 | 看 `ms`：搜索/抓取慢，还是模型慢 |
| 换了配置行为不一样 | `--check` 的 `config` 快照：后端、模型、Key 是否存在、MOD 列表 |

## 限制

- 需要桌面会话（内部要建一个隐藏的 Tk 窗口）；
- 默认桩模型，只能验证"注入了什么"，不能验证"模型答得好不好"——那要用 `--real`；
- 克隆不含 `git-code/`、`dist/`，与发布流程无关；
- 它本身不联网也能跑（`--check` 与闲聊用例），但新闻/天气/搜索用例会走真实网络。
