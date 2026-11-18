# "121" 架构（v1.0.3 起带 MOD 扩展层）

## 整体结构

- 1 个 Python 主体（agent_gui.py）
- 2 个 JSON（aster_soul.json 运行时状态 / aster_memory.json 角色资产）
- 1 个 SQL（aster_cloud.db 云端记忆 + 训练数据）
- +N 个 MOD（可选，全部在 mods/ 里，主体文件数不因 MOD 改变）

## 六层结构

- **身体层**：启动自愈、线程安全、异常兜底、日志轮转
- **灵魂层**：persona → 模板 → 编译 → 本地 SYSTEM
- **骨架层**：多后端、chat_req 统一、_do_chat 降级
- **双记忆层**：JSON 本地 + SQL 云端
- **交互层**：三面板同构（指令 / JSON / SQL）
- **扩展层（v1.0.3 新增）**：mods/ 扫描 → 校验 → 加载 → 钩子调度，权限能力隔离

## 数据流

用户输入 → 守卫与分流 → 检索 JSON+SQL 记忆 → **MOD `before_prompt` 钩子（可选地注入外部资料）** → 拼接 Prompt → 发送请求（带自动降级） → 写入历史记录 → **MOD `after_reply` 钩子** → 异步提炼 SQL 记忆与训练数据。

MOD 的位置只有两个切口：

1. `before_prompt`：拿到用户原文，返回要注入的资料块；
2. `after_reply`：拿到最终回复，做副作用（缓存、统计等）。

回复本身永远由主体的后端生成，MOD 不能替 Aster 说话。

## MOD 加载顺序

1. `scan()`：只读 `manifest.json`，不执行代码；
2. 校验：id / 目录名 / `api` / 权限白名单 / 钩子白名单 / `main.py` 是否存在；
3. `load()`：`importlib` 导入 → 校验 `MOD` 声明 → `setup(ctx)`；
4. 只有 `aster_soul.json` 的 `mods.enabled` 里的 MOD 才会被加载。

失败只影响单个 MOD：其余照常，对话照常。

## 防屎山原则

1. 主体文件数恒定（永远 1 主体 + 2 JSON + 1 SQL；MOD 住在 mods/ 里，可整个删掉）
2. 三面板同构（傻瓜式维护）
3. 新字段走 _migrate 自动补全（不破坏旧版）
4. 默认开启防护（守卫 / 净化 / 备份 / 超时）
5. 降级不崩（后端挂了自动换）
6. MOD 边界清晰（没声明权限就调不到能力；钩子异常不炸主体）
