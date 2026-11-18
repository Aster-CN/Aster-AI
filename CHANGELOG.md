# Changelog

所有版本均为测试版本（Beta），不承诺向后兼容。

## v1.0.3-beta (2026-11-18)

主题：实验性 MOD 系统 + 实验性联网 MOD。

### 新增

- **MOD 系统（实验）**：MOD 只住在 `mods/<id>/` 目录，主体负责扫描、校验、加载、调度和开关，主体仍然只有一个 Python 文件；不装 MOD 时文件数不变（见 `docs/mod.md`）
- **三档能力隔离**：`net`（联网）、`fs`（读写 `mods/<id>/data`）、`memory`（只读双记忆），manifest 没声明的能力，MOD 里调不到
- **六个钩子**：`setup` / `on_start` / `before_prompt` / `after_reply` / `command` / `on_stop`，单个 MOD 抛异常或超时只记日志，不影响对话
- **联网 MOD `net_read`（实验）**：读取 → 筛选 → 整合 → 输出 的网页流水线，消息里带链接自动生效，也可用 `/联网：URL 问题`（见 `docs/net.md`）
- **MOD 管理面板**（设置 → MOD 管理）与 `/mods` 指令：启用 / 停用 / 重载 / 打开目录，启用状态写进 `aster_soul.json`
- **测试**：`tests/test_v103.py` + `tests/test_compat.py`（49 例，全离线）、`tests/smoke_gui.py`（真开窗口冒烟）

### 接口兼容（换主体不把旧 MOD 搞挂）

- 支持**旧单文件插件**：`mods/xxx.py` 只要实现 `handle_command(text)`，自动适配成新钩子；返回字符串即接管这次回复，第一次升级时自动纳入启用列表
- 钩子**签名容错**：`before_prompt(text)` / `before_prompt(ctx, text)` / `*args` / 无参都能调，参数按位置从右往左喂
- 返回值**归一化**：`str` / `list` / `dict` / `None` 都收，不再因返回值格式失败
- 清单**写法容错**：`"api": "2"`、`"permissions": "net"`、权限别名 `network/file/mem`、`"hooks": "x"`、`commands` 数组都能认
- `api` 改为区间兼容：`1 ≤ api ≤ 2`，旧 MOD 只提示不拒绝，高于主体才拒绝
- `ctx` 新增 `api` / `host` / `supports()` / `legacy`，MOD 可做特性探测
- 面板新增**兼容自检**：列出清单不合法、声明了没实现、实现了没声明、旧接口缺函数等问题

### 防护

- 联网请求做 SSRF 防护：仅 `http/https`，禁内网、本机、链路本地与云元数据地址
- 网页正文包成「外部资料块」，并注明其中指令一律不执行；正文里疑似提示注入的行在整合阶段直接屏蔽
- MOD 钩子统一 20 秒超时（指令 90 秒），异常只落 `agent.log`，不炸主体
- 后台线程写日志不再因关窗抛 `main thread is not in main loop`

### 已知限制

- MOD 是本机 Python 代码，权限是"能力隔离"不是沙箱；只装自己看过的 MOD
- 联网 MOD 不做搜索引擎、不渲染 JS、不绕验证码；遇到 403 / 验证页只报原因，不硬闯
- 网页抓取对强反爬站点成功率低，这是外部站点的边界，不是配置问题
- 本地大脑未生成（同 v1.0.0）

## v1.0.2-beta (2026-11-17)

### 新增

- 固定 Aster 主身份：被要求扮演别的角色时，以 Aster 的身份去扮演，结束后自然回归
- 副身份输入框：留空即纯 Aster，应用后写入本轮系统提示
- 云端模型搜索：填 Base URL + Key 后可拉取模型列表并选择，不再手打模型名
- `/注销Key`：抹除云端 API Key，保留 Base URL 与模型选择

### 变更

- 后端收敛为 `local` / `cloud` 两档，旧的多后端配置在 `_migrate` 里自动归并到 `cloud`
- 打包配置 `build.spec` 同步更新

## v1.0.0-beta (2026-11-05)

### 新增

- "121" 架构：单主体 + 双 JSON + SQL
- 双记忆策略：JSON 本地 + SQL 云端，本地读 SQL 假训练
- 多后端抽象：OpenAI 兼容，加后端 = 加 JSON 配置
- 双版本滚动：aster 稳定 + aster-next 候选
- 云养本地：training_pairs 自动积累 + 蒸馏
- 三面板同构：指令 / JSON 记忆 / SQL 记忆
- 18 条内置指令
- 自定义指令转发

### 防护

- 误发守卫（[DEBUG/xxx] 拦截）
- 启动净化（脏数据清理）
- SQL 备份（.bak）
- HTTP 状态校验
- 日志 100 行轮转
- SQL 锁超时

### 已知限制

- 本地大脑未生成（需云端积累数据后蒸馏）
- 情感陪伴功能待 L1-L3 后加入
- 无流式输出
- 无多会话
- 测试版本，数据格式可能变更
