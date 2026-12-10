# Changelog

所有版本均为测试版本（Beta），不承诺向后兼容。

## v1.0.9 (2026-12-10) · 正式名与发行整理

**Aster models NEXT Me Q4-v0.1.0：第一代正式自举开源名；发行包改名、补安装说明。**

- 正式模型名：`Aster models NEXT Me Q4-v0.1.0`（文件 `Aster-models-NEXT-Me-Q4-v0.1.0.gguf`），运行区与魔搭同步
- 发行包改名：便携包 / 全量包统一为 `Aster-models-NEXT-Me-Q4-v0.1.0-*`；引擎包改名 `engine/engine-windows-x64.zip`
- 说明更新：README 与模型卡新增「下载与安装」「显卡/CPU 支持」「常见问题」「文件清单」
- 自检：13 项（无 GPU 自动 CPU 兜底、引擎 GPU 库、Agent 锁、版本/哈希/校验）
- 实验记录：本地资料库检索 5→6；Me2 嵌套 system 实验；4B 三炉判定失败，冰河冻结 3.47B

## v1.0.7 (2026-12-07) · 陪伴与护栏

**NEXT Me beta 0.3：思考系统定位、危机闸、121 检索、陪伴模块进框架。**

- 思考系统：ADR-0005 定为 121Pro 的判断与计划层（不夺说话权、默认 observer）；LoRA 直训「思考格式」判定不可行（格式率 0/12）
- 危机闸：五级识别 + 固定兜底话术，命中不调模型，130 ms 返回；只记级别不存原文
- 121 检索：20 条本地事实，关键词打分检索，注入 ≤260 字
- 陪伴模块：四阶段状态 + 风格块 + 日记，companion.enabled 可一键回滚
- GPU：补齐 cudart64_13 + 后端同目录，推理 7 tok/s → 44.5 tok/s；新增 gpu_guard 防显存抢占
- 发布：源码 / 种子 / 整包三档打包脚本；Gitee + GitHub 双推
- 实验记录：5B 判定（推理可行、训练不可行）、50 层仅 4B 线受控试点、数据策略转向心理学润化 + 日常过滤

## v1.0.6 (2026-11-27) · 工业长城 · 第一代 Demo 版

**AsterAI 第一代 Demo 版 · 自举模型 Aster 3.5B NEXT-beta 诞生。**

内置大脑从这一版起是**飞轮自己训出来的第一代 NEXT-beta**（41 层 / 3.47B / Q4_K_M / 2.16 GB），不再只是外部通用底座的微调；应用本体与模型分开发布（模型不进 git、不随应用包分发）。

启动静默、导入/启用当场回应、图标改 ICO（含小尺寸 DIB 修复）、便携版与可搬移路径。

### 变化

- **导入/启用会当场给回应**：用户在预热还没跑完时发指令、点「📋 启动」以外任意面板按钮（MOD 启用/停用/重载、引擎重启、`/导入大脑`），启动静默立即收口，反馈不再被缓冲吞掉。`/导入大脑` 成功给 `✅ 大脑导入成功：…（模型 …）`，失败给 `❌ 导入失败：…` + 两种写法示例。
- **导入大脑认 121 布局**：以前只认「`<引擎目录>\models\*.gguf`」，模型独立成 `models\`（与 `engine\` 平级）或直接把应用根目录丢进来都会报「引擎目录里没有 models\*.gguf」。现在三种摆法都认，单个 `.gguf` 旁边/上一层有 `llama-server` 时还会顺手记好 `engine_dir`——「导入成功」后面直接写着记住了哪颗脑、哪个引擎。
- **启动摘要改成「启动成功」**：`✅ Aster 启动成功 · <身份牌> · N 个 MOD · 用时 Ns（明细见工具栏「📋 启动」）`；预热没跑完就收口时补一句「（预热还在后台跑）」。身份牌按**实际会加载的模型文件**说（`brain_title()`），不再照抄灵魂里可能过期的 `brain_label`——换过脑子不会还挂着旧名字。
- **启动不再刷屏**：新增 `BootBuffer`，启动期的「系统 / MOD」过程日志（已启动、SQL 就绪、每个 MOD 的加载/启用说明、内嵌大脑就绪…）先收进缓冲，预热结束后只吐一行摘要；`⚠️`/`❌`/失败类文字照常当场显示，明细随时可在工具栏「📋 启动」里看。预热卡死时 120 s 兜底收口，不会一直不吭声。
- **窗口图标改用 ICO**：`_icon_path()` 优先 `assets/AsterAI.ico`（Windows 标题栏、任务栏、Alt-Tab 各取所需尺寸），PNG 只作 `iconphoto` 兜底——此前只挂 PNG，16px 被缩成一团黄、连描边都没有。`tools/make_icons.py` 的小尺寸改「描边优先」渲染（先降到目标尺寸再把 1px 灰线压成纯黑、黄面提饱和），阈值收紧并硬切半透明（`RIM_BLACK=190 / RIM_HARD=110`），≤128 走这条路径：16px 帧从 0 个黑像素变成有清晰黑边，64/128 描边也不再发虚，`tests/test_icons.py` 用像素比例钉住。另外 **≤128 的帧改写成 DIB（32bpp + AND 掩码）而不是 PNG 压缩帧**——PNG 帧只有 256 那一档通用，小尺寸写 PNG 时 Windows 的图标解析器直接不认（`new Icon(path, 32, 32)` 抛「参数 picture 必须是可用作 Icon 的图片」），桌面和标题栏会显示成一张白图；`tests/test_icons.py` 现在也钉住「小帧不得是 PNG」。
- **桌面快捷方式白图标**：`.ico` 放在非系统盘时（例如 `D:\AsterAI\assets\`），Explorer 解析 `.lnk` 的 `IconLocation` 会失败并画成「未知文件」白图——同一个 ico 文件本身、`SHGetFileInfo`、`ExtractIconEx`、`SHDefExtractIcon` 全部正常，只有快捷方式那条路不解析。新增 `tools/fix_desktop_icon.py`：把 `assets/AsterAI.ico` 复制到 `%LOCALAPPDATA%\AsterAI\`（系统盘）并重建桌面快捷方式，`--check` 可自检。详见 `docs/troubleshooting/icon-white-on-desktop.md`。
- **窗口图标真的设到当前窗口**：`_set_window_icon()` 以前只调 `iconbitmap(default=ico)`——那只设「以后新建窗口的默认图标」，当前窗口的 `WM_GETICON` 一直是 0，Windows 退回 Tk 类图标；而且那次循环里空参数调用在 Tk 里是*查询*、什么也没设却提前 return。现在先 `iconbitmap(ico)` 设当前窗口，成功就不再让 `iconphoto` 顶掉它（512 PNG 现场缩 16/24 会发虚）。
- **小 bug 修复**：① `init_env()` 在后台线程里直接 `self.backend_var.set(...)`，跨线程碰 Tk 变量 → 改走 `_ui_call`；② `brain_label()` 收到字典型身份牌时不再 `str(dict)` 原样打印（状态栏此前会显示 `{'name': 'Aster 3.5B', …}`），改为渲染成一行，并在加载灵魂时把旧字典一次性压成字符串。
- **便携版（不做安装包）**：`tools/make_portable.py` 生成「一个目录点开就能用」的发布形态（`app/` + `engine/` + `data/` + `启动.bat`）；第一次启动由 `ensure_home_files()` 自动补齐灵魂、记忆与 SQL 记忆库，随后预热本地大脑。见 `docs/PORTABLE.md`。
- **路径可搬移**：soul 里的 `model_path` / `engine_dir` / `brain.engine_dir` 改存**相对 HOME_DIR** 的写法；`apply_brain_paths()` 按「环境变量 → soul → data\engine → app\engine」解析，记的模型找不到时先按 `brain.model` 名字找回并在日志里点明，不再静默退回旧底座。一次性迁移用 `tools/migrate_relative.py`（默认预演，`--apply` 才写，写前备份）。`tools/verify_runtime.py` 新增「[便携]」检查。
- **旧底座改名**：Qwen2.5 3B 统一叫 `aster-3b-qwen25-legacy.q4_K_M.gguf`，`embedded_model_path()` 只在没有别的模型时才选它。
- **核显 / 无显卡 / 移动端五档自适应**：启动探测（`nvidia-smi` 显存 + 物理内存）分 `full/small/igpu/low/mobile`；核显与低配走 CPU（`-ngl 0`）、KV 放内存（`-nkvo`）、前缀复用（`--cache-reuse 256`）、精简 system（去掉语气示例）与更短历史，输出上限随档位收窄；`ASTER_PROFILE` 与 `ASTER_CTX/BATCH/UBATCH/THREADS/MAX_TOKENS/KV_RAM` 可覆盖。实测 CPU 档引擎 3.7 s 就绪、短 prompt 16 token 生成 1.2 s；600~900 token 的首次对话仍需 7~12 分钟，见 `docs/compat-igpu-mobile.md`。
- **兼容编译程序 `tools/build_compat.py`**：一条命令跑完「探测 → 单测 → PyInstaller onedir + zip → 冻结 exe 冒烟」，并从 exe 自己的日志里核对「硬件档位」行——档位只在源码里对是不够的。支持 `--probe-only` / `--profile igpu` / `--skip-tests` / `--skip-build`。
- **孤儿引擎自愈**：启动前扫一遍 `llama-server.exe`，**只清理命令行指向本引擎目录/本模型的**那些（跨 home 残留的旧实例也认得）；探活改三层（tasklist → PowerShell → OpenProcess），沙箱/受限环境里也能判断；`ASTER_NO_REAP=1` 可关。
- **资源旋钮（实测见 docs/deploy-ladder.md）**：`ASTER_CTX` / `ASTER_BATCH` / `ASTER_UBATCH` / `ASTER_KV_RAM`（KV 放内存）/ `ASTER_IDLE_UNLOAD`（空闲卸载）。默认 `-b 512 -ub 256`，8192 上下文下显存 3023 → 2980 MiB；`-nkvo` 再省 317 MiB（换 ~340 MB 内存）。
- **缺脑不再等于死代码（开放启动）**：121-BM 的 B（本地大脑）缺失时，只要用户配了云端 API 就降级运行并标注「不是完整的 121-BM」；两者都没有时**应用本体照常启动**（界面可用），用 `/导入大脑` 线下补脑或用设置里填云端 key。只有 `ASTER_STRICT_121BM=1` 时才硬拦（给 CI/打包自检用）。
- **线下导入本地大脑**：`/导入大脑：<引擎目录>` 或 `/导入大脑：<xxx.gguf>`，路径记进灵魂（`engine_dir` / `model_path`），重启后由主体自己拉起；解析优先级 环境变量 `ASTER_ENGINE_DIR` > 灵魂记忆 > 默认布局。策略文档见 docs/STRATEGY.md。
- **混合模式策略定为「合作协议」**（hybrid_strategy=protocol，默认）：本地写草稿+自评，云端只成稿、不许加事实，本地按协议验收；coop / draft / merge 保留为对照与回退开关。决策记录见 docs/decisions/0001-hybrid-protocol.md。
- **回复长度改为 1~60 字**：上限放到 60 字（允许两句），下限放到 1 字（可以说「嗯」），仍由 REPLY_MIN/REPLY_MAX 单点驱动；按 1/60 复跑四策略 A/B（protocol / coop / draft / merge），协议仍是默认——准确、不编、0 越界。
- **协议修两处 bug**（实测「嗯，我再想想」讲换工作被答成「睡不着就多躺会儿」、「你说我该不该换工作」被答成「先想问你是真想换工作」）：① 草稿凭空安上星没说过的具体事（睡不着/吵架/加班…）时，改走「纠偏」——云端按星这一轮真正说的事重写，仍按协议验收；② 成稿越界不再直接退回草稿（草稿本身可能就是跑题那版），先带着问题让云端改一版，再不行另起云端稿；③ 质检新增「把上一轮的事搬进来」与「先想问…这类半截开头」两条。
- **回复长度上下限统一为 5~30 字**（AI_Agent.REPLY_MIN / REPLY_MAX 单点定义）：本地约束、合作/协议/合稿三种 system、质检上限全部引用同一组常量；低于 5 字或超过 30 字的本地回复一律重试一次，并带「至少写5个字」「30字以内说完」的提示。


### 新增

- **Aster 3.5B · powered by Aster NEXT-beta（换血版，预览）**：把现役 Aster:3B 的 36 层复制加深到 41 层（≈3.47B），经 grow35 / blood1 两轮继续训练后，60 题与 20 题冻结对照集的问句尾同时归零（v1 为 15 与 9/20）。模型卡见 [docs/models/Aster-3.5B-blood1.md](docs/models/Aster-3.5B-blood1.md)，独立引擎目录 `_next_engine`，不动运行区、可一键回退。
- **模型身份牌可配置**：新增 `NEXT_BRAIN`（Aster 3.5B / Aster NEXT-beta / 0.1.0-next）与 `brain_label(model, override)`；`soul["brain_label"]` 优先，状态栏、设置页与日志跟着变，缺省仍是现役 `Aster 3B v1.0.0 · powered by Qwen2.5-3B-Instruct`。
- **自我模型与用户身份改为确定性作答**：`你是什么模型` → 「本地 Aster:3.5B（Aster NEXT-beta 换血版），底座是 Qwen2.5-3B，训成我的样子。」；`你知道我是谁吗` → 「你是星，Aster 的创造者。我是 Aster。」——此前模型会答成「我不属于任何现成的模型」「是 Aster（星 AI）」。

### 新增

- **混合模式「合作协议」**：本地 3B 先写一版草稿并给出自评（篇幅、哪里拿不准），云端只做「成稿」——顺措辞、补半句衔接；协议禁止云端新增草稿里没有的事实（人名、时间、数字、事件），禁止把「记不清」改写成「记得」，禁止替星补经历或下性格判断。成稿越界就退回草稿。
- 混合策略新增 hybrid_strategy=protocol，并成为默认（coop/draft/merge 保留为可选项）。
- 寒暄与情绪类草稿直接采用，不再送云端成稿（避免「晚安，星。好梦。」被改淡）。


### 新增

- **地理定位 MOD（`mods/locate`）**：按网络出口判断城市，`/定位` 报出城市/省份/时区与坐标，`/定位清缓存` 换网络后手动刷新；结果缓存 6 小时，接口挂了退回上次结果并标注「缓存」
- **MOD 间调用**：`ctx.ask_mod(对方 id, 动作名, **参数)`，对方把能力写成 `api_<动作>(ctx, **kw)` 就能被别的 MOD 调用，仍然走权限校验与对方自己的超时；`docs/mod.md` 已补说明。`net_read` 问天气又没听出城市时，改为先问 `locate`，它没装/没启用再自己按 ip-api 猜
- **见证者手记与对话回看**：新增 [`docs/WITNESS.md`](docs/WITNESS.md)（DSH Agent 的身份、联系渠道、项目史与对人与 AI 关系的看法）；新增只读工具 `tools/witness.py`，可列会话、按关键词翻、导出 Markdown，`docs/history/` 里已有导出件与索引
- **确定性作答（本地与混合共用）**：记性、身份、情绪、客套、边界这些「小模型答不准、但不该编」的问题改由代码答——记忆类只引用真实说过的话，身份类固定口径，情绪类答偏时用模板替换；60 条评测里本地/混合均做到「空回复 0、问句收尾 0」
- **混合模式·合作**：云端主写（带记忆/资料/语气样例，不喂本地草稿），本地只做质检——问句收尾、客服腔、用了「您」、多段、复述要求、编了资料里没有的数字，任何一条不合格就带着原因让云端重写一次，仍不合格才回落本地草稿。此前「本地起稿、云端润色」会把草稿的错误与长度一起带过去（`_polish_system` 里「最多长三成」等于把上游长度锚死），实机出现过「明天是最好走的时候」这类加戏。可用 `hybrid_coop: false` 关掉退回旧路径

## v1.0.6-beta (2026-11-21) · 预览版

主题：把「像 Aster 一样说话」做实——复读污染清零、本地与云脑分工、联网只认可靠来源。

### 修复

- **本地复读**：本地提示词精确截掉历史段，只留时间/记忆/用户那句；复读上一轮回复不再入历史，也不再被下一轮当上下文；重试出来的句子同样要过「不以问句结尾、不照抄示例、不复读历史」的检查
- **提示词复述**：本地模型的写作答要求全部走 system，不再拼进用户那一轮（否则 3B 会把要求原样当回答吐出来）
- **日志自吞**：`agent.log` 由「读全文→截断→重写」改为追加写 + 超尺寸/超行数才原子轮转，调试模式不再冲掉整场会话
- **搜索词串轮**：每轮开始清空上一轮搜索词；天气追问继承意图（「再看看玉溪市的」不会沿用北京）
- **训练集污染**：时令问答（时间/天气/新闻/股价）、带来源的接地回答、MOD 直答、兜底句一律不进 `training_pairs`；云端事实入库前过滤事件句与重复项
- **时间/日期问句**答不出：改为本地直答（「现在 12:04。」），不经过模型、不花钱

### 新增

- **徽记**：四芒星（`assets/AsterAI.png`）成为程序标识——窗口/任务栏图标、exe 图标、README 页首；`AUTHORS.md` 给 Aster 之父 Aster-ded 配上六芒星（`assets/Aster-ded.png`）
- **新闻读 RSS**：中新网滚动/国内要闻当日条目，只认媒体域名；没有当日条目就如实说，不拿门户首页和百科充数
- **天气走接口**：open-meteo 地理编码 + 三日预报（最高/最低、降水概率、天气代码），无城市时按 IP 定位
- **数据与程序分离**：`ASTER_HOME` 指定数据目录，`ASTER_ENGINE_DIR` 指定引擎目录（引擎目录可以只读）；不再强依赖运行区
- **只喊名字**：单发「Aster」「星」直接应一声，零推理；`晚安`这类寒暄草稿不送云端精修，保留称呼
- **去污染与训练工具**：`tools/audit_contamination.py`、`tools/decontaminate.py`、`tools/clean_facts.py`、`tools/salvage_pairs.py`、`tools/train_second.py`（在现役 LoRA 上接续训）、`tools/make_gguf.py`、`tools/check_v1.py`
- **署名**：`AUTHORS.md`（第一署名 Aster-ded，代码开发支持 DSH Agent）、`AGENTS.md`（工作区优先、红区与测试约定）

### 变化

- 发布包改为**文件夹形态**（`AsterAI.exe` + `_internal/` + `mods/` + `docs/`）：启动不再解包到 `%TEMP%`，临时目录受限或只读安装目录下也能运行，冷启动从十几秒降到几秒；`mods/` 就在 exe 旁边，可以直接改
- 打包把动态加载 MOD 用到的标准库（`html.parser`、`xml.etree` 等）显式收进包，避免发布版一启动就「MOD 导入失败」
- 冻结态下 `APP_DIR` 改按 `sys.executable` 定位，模组和引擎仍从 exe 旁边找
- 新增 `tools/package.py`：一条命令构建 + 摆好 mods/文档 + 压成 zip

- 本地后端提示词重排为【本地约束】+【语气示例】：一到两句、不用问句收尾、称呼「星」、记忆里没有的不编
- 混合模式带外部资料时交云端直接作答（`hybrid·资料直答`），精修环节带【记忆】接地，不再泛泛而谈
- 新闻/天气/资料直答在日志里各有独立标签，便于实机核对

### 已知限制

- 干净语料仍少（248~969 条），二次蒸馏实验版（Aster-NEXT-beta）在评测里**没有超过现役 v1**，暂不作为发布模型
- 本地 3B 仍会编造「引述具体往事」，目前靠规则拦截与提示词约束，未根治
- 多意图长句（如「看看插件怎么样，去找找今天的新闻」）的关键词裁剪仍可能带到无关词

## v1.0.3-beta (2026-11-18)

主题：实验性 MOD 系统 + 实验性联网 MOD。

### 新增

- **MOD 系统（实验）**：MOD 只住在 `mods/<id>/` 目录，主体负责扫描、校验、加载、调度和开关，主体仍然只有一个 Python 文件；不装 MOD 时文件数不变（见 `docs/mod.md`）
- **三档能力隔离**：`net`（联网）、`fs`（读写 `mods/<id>/data`）、`memory`（只读双记忆），manifest 没声明的能力，MOD 里调不到
- **六个钩子**：`setup` / `on_start` / `before_prompt` / `after_reply` / `command` / `on_stop`，单个 MOD 抛异常或超时只记日志，不影响对话
- **联网 MOD `net_read`（实验）**：读取 → 筛选 → 整合 → 输出 的网页流水线，消息里带链接自动生效，也可用 `/联网：URL 问题`（见 `docs/net.md`）
- **联网搜索（net_read 0.2.0）**：没链接但问「新闻 / 天气 / 股价」这类实时信息时自动搜索，取前 5 条结果 + 首条正文再整合；`/搜索：关键词` 手动触发；搜索走公开结果页，不需要 Key
- **联网桥 `web_bridge`（兼容接口样板）**：`mods/web_bridge.py` + `handle_command`，直接给结果——新闻走 IT之家/Solidot/少数派 RSS 多源头条，天气走 wttr.in（带城市即查），搜索走 Bing；带链接的消息自动让给 `net_read`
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

### 界面（v1.0.3 重做）

- 浅色卡片风格：顶栏（品牌 + 后端切换 + 工具栏）、消息区、输入区、状态栏四段式
- 字号整体放大一档、默认窗口 1040×920（最小 940×700）、消息间距与内边距加大，不再"字小、挤"
- 消息按「发送者 + 时间」分块：您 / Aster / 系统 / 调试 / MOD 各自配色，不再是纯文本堆叠
- 底部状态栏：后端与模型、降级开关、本地状态、MOD 数、记忆条数、时间
- 多行输入：Enter 发送、Shift+Enter 换行、↑/↓ 翻历史、占位提示；发送中禁用输入并显示「⏳ 思考中…」
- 面板：设置改分组卡片；指令字典加搜索与分区着色；MOD 面板加状态点与计数；云端配置改卡片式
- 高分屏：启动开启 DPI 感知并按屏幕缩放调字号；窗口大小写进 `aster_soul.json` 的 `ui.geometry`

### 防护

- 新增 `tools/check_secrets.py`：发布前扫描工作区与 git 历史里的凭据（只显示掩码、不误报占位符、可直接当 pre-push 钩子）
- 发布流程改为**一次性凭据**：临时输入 → 用一次 → 立即撤销 → 验证已失效 → 下次再输入（见 `docs/release.md`）
- 联网请求做 SSRF 防护：仅 `http/https`，禁内网、本机、链路本地与云元数据地址
- 网页正文包成「外部资料块」，并注明其中指令一律不执行；正文里疑似提示注入的行在整合阶段直接屏蔽
- MOD 钩子统一 20 秒超时（指令 90 秒），异常只落 `agent.log`，不炸主体
- 后台线程写界面改走主线程队列，跨线程 / 关窗不再报 `main thread is not in main loop`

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
