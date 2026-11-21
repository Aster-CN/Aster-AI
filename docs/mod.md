# MOD 系统（实验，v1.0.3 起）

## 为什么是 `mods/` 文件夹

Aster 的"防屎山原则"第 1 条是**文件数恒定**：1 个主体 + 2 个 JSON + 1 个 SQL。

所以 MOD 不往主体里写代码，也不改主体文件结构：

- MOD 全部住在 `mods/<id>/` 里，一个目录就是一个 MOD；
- 主体只多了一段"加载器"（`ModManager`），负责发现、校验、调度、开关；
- **不装 MOD 时，文件数还是 4 个**，删掉 `mods/` 目录即可完全回到 v1.0.2 的形态；
- 关掉一个 MOD = 不在 `aster_soul.json` 的 `mods.enabled` 里，主体连 `main.py` 都不会导入。

## 目录结构

```
mods/
└── net_read/              # 一个 MOD 一个目录，目录名 = manifest 里的 id
    ├── manifest.json      # 声明：id / API 版本 / 权限 / 钩子 / 命令 / 默认设置
    ├── main.py            # 代码：只导出 MOD 声明和钩子函数
    ├── README.md          # 给人看的说明（可选）
    └── data/              # 只有声明了 fs 权限才有；MOD 自己的数据目录
```

## manifest.json

```json
{
  "id": "net_read",
  "name": "联网读取",
  "version": "0.1.0",
  "api": 2,
  "description": "一句话说明这个 MOD 干什么",
  "permissions": ["net"],
  "hooks": ["on_start", "before_prompt", "command", "on_stop"],
  "commands": {"/联网": "读取网页并基于正文回答：/联网：URL 你的问题"},
  "settings": {"timeout": 15, "max_chars": 6000}
}
```

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | 是 | `[a-z0-9_]{2,32}`，必须和目录名一致 |
| `name` | 否 | 面板里显示的名字 |
| `version` | 否 | MOD 自己的版本号 |
| `api` | 是 | MOD 接口版本，当前 `2`，最低兼容 `1`；高于主体直接拒绝加载（见下节） |
| `description` | 否 | 面板详情里展示 |
| `permissions` | 是 | 只能是 `net` / `fs` / `memory`，出现别的值整个 MOD 拒绝加载 |
| `hooks` | 否 | 声明要用哪些钩子；省略则自动探测 `main.py` 里存在的函数 |
| `commands` | 否 | `{"/指令": "说明"}`，只在 MOD 启用时出现在指令面板 |
| `settings` | 否 | 默认参数，`ctx.settings` 里能读到，可被 `aster_soul.json` → `mods.settings.<id>` 覆盖 |

## 钩子

`main.py` 里按需实现，签名里的第一个参数永远是 `ctx`：

| 钩子 | 签名 | 何时跑 | 返回值 |
|---|---|---|---|
| `setup` | `setup(ctx)` | 加载时一次；返回 `False` 表示加载失败 | 无 |
| `on_start` | `on_start(ctx)` | 启用后一次 | 无 |
| `before_prompt` | `before_prompt(ctx, text)` | 每次发消息前（在拼 Prompt 之前） | `dict` 或 `None` |
| `after_reply` | `after_reply(ctx, user, ai, backend)` | 拿到回复后 | 无 |
| `command` | `command(ctx, name, arg)` | 用户输入该 MOD 的 `/指令` | `dict` 或 `None` |
| `on_stop` | `on_stop(ctx)` | 停用 / 重载 / 退出前 | 无 |

`before_prompt` 和 `command` 返回的 dict 支持这些键：

| 键 | 说明 |
|---|---|
| `context` | 要注入本轮的"外部资料块"，主体会拼进 Prompt |
| `sources` | 来源链接列表，写进调试日志，方便回查 |
| `question` | `command` 场景下的提问，主体拿它去问模型 |
| `note` | 一句状态提示，显示在对话区（例如"已读取 xxx，筛选 600 字"） |
| `error` | 出错原因，显示给用户；有它就不注入任何内容 |

钩子在独立线程里执行，**统一 20 秒超时**（`command` 90 秒）；抛异常或超时只写进 `agent.log`，正文回复照常进行。

## 接口兼容（换主体不许把旧 MOD 搞挂）

MOD 是生态，主体是会升级的那一方。所以加载器在**调用侧**做兼容，而不是要求 MOD 跟着改：

### 1. 三种 MOD 都能加载

| 形态 | 位置 | 接口 | 说明 |
|---|---|---|---|
| 目录型 | `mods/<id>/manifest.json` + `main.py` | `api=2`（当前） | 权限隔离、钩子齐全 |
| 目录型（旧） | 同上，`"api": 1` | `api=1` | 照常加载，面板里提示"建议升级"，不拒绝 |
| 单文件型 | `mods/xxx.py` | `handle_command(text)` | v1.0.2 本地自建插件，自动适配 |

单文件型只要实现 `handle_command(text)`，返回字符串就**整段接管这次回复**（显示为 `AI (mod:xxx)`），返回 `None` 就交给主模型。可选实现：

```python
MOD_NAME = "联网搜索"          # 面板显示名
MOD_VERSION = "1.0"
MOD_DESC = "一句话说明"
def get_description(): ...     # 覆盖面板详情
def on_load(): ...             # 加载时调用（0 个参数或 ctx 都行）
```

首次启用 MOD 系统时，已有的 `mods/*.py` 会被记为「已见过」，**保持你原来的启停状态**；之后**新丢进 `mods/` 的单文件插件会被自动接管一次**（丢进去就生效）。接管记录写在 `mods/.legacy_seen.json`（跟着 mods 目录走，`aster_soul.json` 被重置也不会丢），你手动停用过的不会再自动打开。

### 2. 钩子签名容错

参数按位置从右往左喂，写几个给几个：

| 你写的 | 实际收到 |
|---|---|
| `def before_prompt(ctx, text)` | `ctx, text`（推荐） |
| `def before_prompt(text)` | `text` |
| `def before_prompt(*args)` | `ctx, text` |
| `def on_start()` | 无参数 |
| `def command(name, arg)` | `name, arg` |

参数个数对不上时会在 `agent.log` 里明确写"钩子参数个数不匹配，检查函数签名"，不会静默失败。

### 3. 返回值归一化

`before_prompt` / `command` 返回什么都收：

| 返回 | 处理 |
|---|---|
| `{"context": "..."}` | 原样使用 |
| `"一段文字"` | 当作 `context` |
| `["第一行", "第二行"]` | 拼成 `context` |
| `None` / `""` / `False` | 视为"这次不注入" |

### 4. 清单写法容错

旧写法会自动纠正并在面板/自检里提示，不报错：

| 旧写法 | 等价写法 |
|---|---|
| `"api": "2"`（字符串） | `"api": 2` |
| `"permissions": "net"` | `"permissions": ["net"]` |
| `"permissions": ["network"]` | `["net"]`（另有 `http` / `web` / `file` / `disk` / `mem` 等别名） |
| `"hooks": "before_prompt"` | `["before_prompt"]` |
| `"commands": ["/演示"]` | `{"/演示": ""}` |

### 5. 兼容自检

设置 → MOD 管理 → **兼容自检**，一次性列出每个 MOD 的问题：清单不合法、声明了没实现、实现了没声明、旧接口缺 `handle_command`、api 过旧等。建议升级主体后先跑一遍。

## ctx：MOD 能拿到什么

`ctx` 是加载器递给 MOD 的唯一入口，只有 manifest 声明的权限才拿得到对应能力：

| 属性 | 需要声明 | 说明 |
|---|---|---|
| `ctx.id` / `ctx.dir` / `ctx.data_dir` | — | MOD 自己的 id 与目录 |
| `ctx.settings` | — | manifest 默认值 + `aster_soul.json` 覆盖值 |
| `ctx.api` / `ctx.host` | — | 主体接口版本与 `{"name","version","api","api_min"}`，用来做特性探测 |
| `ctx.supports("net")` / `ctx.supports("net.post")` | — | 判断能力是否可用，避免"用不了的接口直接崩" |
| `ctx.legacy` | — | 是否走旧单文件接口（单文件插件为 `True`） |
| `ctx.log(tag, msg)` | — | 写日志，落到 `agent.log`，界面上带 `MOD/<id>` 前缀 |
| `ctx.net.get(url, timeout=15, headers={}, max_bytes=800000)` | `net` | 只用 http/https；禁内网、本机、链路本地、云元数据地址 |
| `ctx.net.post(url, data=..., json_body=...)` | `net` | 同上 |
| `ctx.fs.read/write/exists/list` | `fs` | 路径被锁在 `mods/<id>/data/` 里，`../` 直接报错 |
| `ctx.memory.json_facts()` / `recent(n)` / `sql_facts(limit)` | `memory` | 只读副本，改了不会写回 Aster 的记忆 |
| `ctx.ask_mod("locate", "city", timeout=10, **kw)` | — | 调另一个已启用 MOD 的 `api_<动作>(ctx, **kw)`；对方没装 / 没启用 / 没这个接口都抛 `ModError`，调用方自己兜底 |

没声明就访问会抛 `ModError`，错误由加载器捕获，写成 `⚠️ MOD xxx 未声明 net 权限`。

### MOD 之间怎么互相调用

`ctx.ask_mod(对方 id, 动作名, **参数)` 是正规通道：不共享模块对象、不绕过权限，调用仍在
对方自己的线程和超时里跑。对方把能力写成 `api_` 开头的函数即可被调用：

```python
# mods/locate/main.py
def api_city(ctx):
    return {"city": "昆明", "tz": "Asia/Shanghai"}

# mods/weather/main.py
try:
    where = ctx.ask_mod("locate", "city")          # 调 api_city
except Exception:
    where = {}                                      # 对方没装，走自己的兜底
```

`setup(ctx)` 不用写进 `hooks`：加载时主体会自动调用它，返回 `False` 表示加载失败。

## 最小 MOD

`mods/hello/manifest.json`：

```json
{
  "id": "hello",
  "name": "打招呼",
  "version": "0.1.0",
  "api": 2,
  "permissions": [],
  "hooks": ["before_prompt", "command"],
  "commands": {"/你好": "回一句问候"}
}
```

`mods/hello/main.py`：

```python
MOD = {"id": "hello", "api": 1}

def setup(ctx):
    ctx.log("hello", "加载完成")

def before_prompt(ctx, text):
    if "你好" in text:
        return {"context": "【内部提示】星在打招呼，回答可以简短一点。"}
    return None

def command(ctx, name, arg):
    return {"context": "（MOD 注入的上下文）", "question": arg or "你是谁？"}
```

启用：设置 → MOD 管理 → 选中 `hello` → 启用/停用。状态写在 `aster_soul.json`：

```json
"mods": {"enabled": ["hello"], "settings": {"hello": {"参数": 1}}}
```

## 加载流程与失败处理

1. `scan()`：只读 `manifest.json`（单文件插件只认文件名），**不执行任何代码**，坏的直接记 `last_errors`；
2. 归一化与校验：旧写法先纠正，再查 id / 目录名 / api 区间 / 权限白名单 / 钩子白名单 / `main.py` 是否存在；
3. `load()`：`importlib` 导入 `main.py` → 校验 `MOD` 声明 → 跑 `setup(ctx)`（单文件插件则检查 `handle_command` 并跑 `on_load`）；
4. 面板里 🟢 已加载 / 🔴 启用但加载失败 / ⚪ 停用，失败原因直接显示在详情里。

任何一个 MOD 失败都只影响它自己：其余 MOD 照常加载，对话照常进行。

## 安全边界（说清楚，别误会）

- **MOD 就是本机 Python 代码**，`import` 时就能做任何本进程能做的事；权限表是"能力隔离 + 意图声明"，**不是沙箱**。
- 因此：只装自己看过代码的 MOD，别装来路不明的 `main.py`。
- 加载器能保证的是：不声明就拿不到 `ctx.net` / `ctx.fs` / `ctx.memory`；钩子异常不炸主体；超时不卡死对话；停用后不导入代码。
- 想更安全，可以只启用 `permissions: []` 的纯文本类 MOD（只改 Prompt、只写指令说明）。

## 故障排查

| 现象 | 看哪里 |
|---|---|
| 面板里看不到 MOD | `mods/<id>/manifest.json` 是否存在、`id` 是否等于目录名 |
| 🔴 启用但加载失败 | 面板详情里的错误；`agent.log` 里 `[MOD/<id>]` |
| 指令不生效 | MOD 是否**启用**（只加载不启用时命令不出现）；`/mods` 查看状态 |
| 钩子没跑 | manifest 的 `hooks` 是否包含该钩子；函数名是否拼对 |
| 改完代码没生效 | 面板里点"重载"，或重启程序 |

## 版本兼容

`api` 是区间而不是等号：`MOD_API_MIN(1) <= api <= MOD_API(2)`。

- `api=2`：当前接口；
- `api=1`：照常加载，面板提示"偏旧"；
- `api>2`：主体太老，扫描阶段就拒绝并写清原因——宁可不动，也不带着错误的假设跑；
- 将来主体升到 `api=3` 时，旧 MOD 仍走同一套"归一化 + 签名容错"路径，尽量不改 MOD 就能继续用。
