# 预算台账（粮仓）

- 规则出处：`AGENTS.md` 〇、额度规则
- 余额起点：2026-11-24 ￥36.98；**2026-11-25 按用户新规校准为 ￥30 → 2026-11-25 19:31 再次校准为 ￥25**（余额接续：上次没花完的留到下次；含会话结束后的消耗；高峰期最高按 1、低谷期最高按 0.5 折算）
- 记账口径：云端调用按 token 估；本地代码/测试/文档计 ￥0

## 台账

| 日期 | 步骤 | 额度 | 实际 | 余额 | 备注 |
|---|---|---|---|---|---|
| 2026-11-24 | 孤儿引擎 + 资源旋钮 | ￥0.5 | ￥0 | ￥36.98 | 全本地，未调云端 |
| 2026-11-24 | 制定额度规则（本文件） | ￥0 | ￥0 | ￥36.98 | 本地文档 |
| 2026-11-24 | 核显/无显卡/移动端档位兼容 | ￥0.8 | ￥0 | ￥36.98 | 全本地：探测+参数+精简 system+18 测试+实测冒烟 |
| 2026-11-24 | 兼容编译程序（探测→单测→打包→冻结冒烟） | ￥0.8（沿用余额） | ￥0 | ￥36.98 | 全本地；zip 26.7 MB / 1086 文件；auto 与 igpu 两档冒烟通过 |

## 校准记录

- 2026-11-24：粮仓校准为 ￥36.27（会话本身的 tok 消耗约 ￥0.7，非云端调用）。
- 口径补充：**对话轮次也消耗预算**，所以每一轮都要算；台账里的「实际」应包含本轮的会话成本估算，而不只是云端 API。
| 2026-11-24 | 兼容编译程序复核 | ￥0 | ￥0 | ￥36.27（校准） | 会话成本另计 |
| 2026-11-24 | 本机两档位实测（full vs igpu 三连问） | ￥0（本机实验） | ￥0 | ￥36.27 | 实测 42.9/0.18/0.34s vs 29.4/1.00/1.34s，写入 compat 文档 |
| 2026-11-24 | 移动端档位模拟（本机，mobile 旋钮 + 内存峰值） | ￥0.4 | ￥0 | ￥36.27 | RSS 2.47/2.53 GB，首句 24.5 s、稳态 0.68/0.89 s，精简 system 90 字；数据可移植性已验证 |
| 2026-11-24 | 121mL 移动精简版架构 + 3.5B 内存上限实验 | ￥0.4 | ￥0 | ￥36.27 | WS 3640 MB / 私有提交 1667 MB；Job 限额 2000~3000 全部照跑（mmap 不受提交限）；结论：3.5B Q4 不适合手机，mL 起步用 Q3_K_M 或 1~2B 蒸馏版 |
| 2026-11-24 | 确立双线（P 线 PC / M 线 121mL）+ 双线契约文档 | ￥0.7 | ￥0.10（会话估算，工具 ￥0） | ￥36.17 | 额度含对话消耗；本轮未跑引擎、未调云端 |
| 2026-11-24 | P 线语言兼容 mod（中/英优先）+ 宿主语言指令与重试 | ￥1.5 | ￥0.25（会话估算，工具/引擎/云端 ￥0） | ￥35.45 | 11 例新测试；605 全绿 |
| 2026-11-24 | P 线 3.5B 英文实测 + 英文回合专用 system（去中文 persona）+ 称呼标签修复 | ￥1.5 | ￥1.0（会话估算，含 4 轮真引擎实测；云端 ￥0） | ￥34.70 | 英文 3 条答英文、中文 1 条答中文；605+3 测试 |
| 2026-11-24 | 语言逻辑迁入 lang mod + 端口契约（主体不再内嵌判断） | ￥1.5（沿用本步额度） | ￥0.35（会话估算，工具/引擎 ￥0） | ￥34.35 | 607 全绿；3.5B 端到端：中→中、英→英；mod 禁用/异常自动回落中文 |
| 2026-11-24 | 粮仓校准 | — | — | **￥35.00**（校准，含会话消耗） | 用户校准：余额按 ¥35 计 |
| 2026-11-24 | 首次把 3.5B 同步到工作区外（运行区） | ￥0.5 | ￥0.40（会话估算，工具/引擎 ￥0） | ￥34.60 | 备份 pre_next_20261124_221334；运行区 607 全绿；引擎冒烟「我是 Aster（星 AI）。」「晚安，星。好梦。」；soul 记 brain=aster-3b-next-beta |
| 2026-11-24 | 运行区完整性自检（骨架/模型/本体 + 引擎冒烟） | ￥0.5 | ￥0.25（会话估算，引擎本地 ￥0） | ￥34.35 | tools/verify_runtime.py：exit 0，607 全绿，两问「我是 Aster（星 AI）。」「晚安，星。好梦。」 |
| 2026-11-24 | 整理运行区与工作区（安全清理 A） | ￥0.3 | ￥0.20（会话估算） | ￥34.15 | 工作区清 0.66 MB + 旧打包 25.7 MB 归档到 lab\pkg；运行区清缓存，日志/pid 因应用正在运行而跳过 |
| 2026-11-25 | 便携版 + 相对路径（soul 可搬移、首次启动自动补 data、旧底座改名） | ￥0.5 | ￥0.15（会话估算，工具/引擎/云端 ￥0） | ￥34.00 | 616 全绿；工作区与运行区 agent_gui 同哈希 2E4FBC33F9D7510C；运行区 verify 显示「[便携] ✅ soul 里没有绝对路径」；便携目录改名后仍判「121-BM 完整」 |
| 2026-11-25 | 运行区整理 + 便携 DEMO 组合 + 测试装置瘦身 | ￥0.4（自我封顶，用户未给额度） | ￥0.20（会话估算；工具/引擎/云端 ￥0） | ￥33.80 | 根目录备份归入 _backups\root-20261125；清 2.4 GB .testtmp；修测试写盘；运行区 616 全绿、.testtmp 0.29 MB |
| 2026-11-25 | 决策 0002：安装包 vs 便携版（结论：只做便携版） | ￥0.5 | ￥0.10（会话估算；工具/引擎/云端 ￥0） | ￥33.70 | 写入 docs/decisions/0002-portable-vs-installer.md；未改代码 |
| 2026-11-25 | 便携版开始菜单/卸载脚本（决策 0002 落地）+ 修 bat 编码 | ￥0.5 | ￥0.12（会话估算；工具/引擎/云端 ￥0） | ￥33.58 | 两个 bat 改 ASCII+CRLF（中文被 cmd 截断，曾报 'ershell'）；临时 APPDATA 实测 创建→1 个 lnk→目标/工作目录正确→卸载→0 个 lnk，data 未动；make_portable.py 以后每次构建自带 |
| 2026-11-25 | 运行区目录整理方案（只出方案，未搬） | ￥0.5 | ￥0.20（会话估算） | ￥33.23 | docs/plans/2026-11-25-runtime-layout.md；清掉工作区散落 _test_out.txt；未动运行区文件 |
| 2026-11-25 | 目录整理 v2：models/logs 独立 + 方案按用户想法重写 | ￥0.5 | ￥0.28（会话估算） | ￥32.95 | agent_gui.py 新增 _model_dirs()/_logs_dir()；PID/引擎日志进 logs\\；tests 618 例 OK；docs/plans/2026-11-25-runtime-layout.md 重写；未搬运行区文件 |
| 2026-11-25 | 校准余额 ￥30 + 新规（余额接续 / 峰 1 谷 0.5） | ￥0 | ￥0 | ￥30.00 | 用户 m09632：上次未用完接续；校准值 ￥30 含会话后消耗 |
| 2026-11-25 | A 方案：DEMO 分发包（zip + sha256 + 说明） | ￥0.5（接续） | ￥0.15（会话估算；压缩/引擎 ￥0） | ￥29.85 | AsterAI-DEMO-v0.1.0-next.zip 2,730.6 MB / 179 条目 / testzip OK；SHA256 38262d54…e5e3fe6 |
| 2026-11-25 | 运行区实机启动 + 只读目录崩溃定位 | ￥0.5（接续） | ￥0.20（会话估算，云端 ￥0） | ￥29.65 | 定位 PermissionError: aster_soul.json.tmp（HOME_DIR 不可写时 save_json 崩，未修）；孤儿引擎 pid 3700 被新逻辑清理；实机三问正常 |
| 2026-11-25 | 后台关闭待指令 | ￥0 | ￥0 | ￥29.65 | pythonw / llama-server 全部退出，无孤儿 |
| 2026-11-25 | 目录整理 v2 执行：运行区搬迁（models/logs/启动.bat）+ 根目录精简 | ￥0.5（接续） | ￥0.30（会话估算） | ￥29.35 | 两个 gguf 进 models\\、日志进 logs\\、soul 改相对路径、新增 启动.bat；两边 618 全绿；bm_report「✅ 121-BM 完整」；verify_runtime exit 0；根目录 11 文件 + 10 文件夹 |
| 2026-11-25 | 收尾：额度新规入 AGENTS/台账 + 提交 | ￥0（沿用余额） | ￥0.05（会话估算） | ￥29.30 | AGENTS.md 〇 增加 6~8 条；本台账新增校准行与搬迁行 |
| 2026-11-25 | 回滚到 0078307 + 运行区收进 D:\AsterAI 大文件夹（本体在根，models/mods/logs 独立） | ￥0.5（接续） | ￥0.15（会话估算，本地 ￥0） | ￥29.15 | 回滚：撤销健壮性三修/搬家/soul 保护，实机目录与桌面快捷方式一并退回；重新整理：运行区由 D:\Aster_AI\Aster_AI-code 迁至 D:\AsterAI（根 11 类 + models 3.9 GB / engine 665 MB / git-code 194 MB），文档与工具里 160 处旧路径更新；仓库 618 例、运行区 618 例全绿，verify_runtime exit 0（冒烟「我是 Aster（星 AI）。/ 晚安，星。好梦。」） |
| 2026-11-25 | git-code 红区移回原位 `D:\Aster_AI\Aster_AI-code\git-code`（不随运行区进 D:\AsterAI） | ￥0（沿用余额） | ￥0.05（会话估算） | ￥29.10 | 272 文件 / 193.7 MB，HEAD 仍 4c49167，remote gitee 正常；AGENTS.md 路径同步更新 |
| 2026-11-25 | 运行区只保留应用关联文件（docs/tests/tools 等回仓库） | ￥0.5（接续） | ￥0.10（会话估算，本地 ￥0） | ￥29.00 | D:\AsterAI = 6 文件 + 6 文件夹（assets/engine/models/mods/logs/_backups）；修 verify_runtime 冒烟改用自身目录的 aster_dev、启动脚本认 启动.bat、aster_dev 日志进 logs\；verify exit 0，实机 20s 就绪 / 41s 预热 |
| 2026-11-25 | 修「`.bak` 堆在运行目录」：备份归位 + 内容没变不写盘 | ￥0（沿用余额） | ￥0.05（会话估算，本地 ￥0） | ￥28.95 | `save_json` 备份改落 `_backups\auto\`、内容与磁盘一致时直接返回 False（启动不再重写灵魂）；`load_json` 先读新位置再兼容老 `fp.bak`，坏文件证据落 `*.corrupt`；启动时 `tidy_home_backups()` 把旧的 `*.bak`/`*.corrupt` 收走；新增 `tests\test_backup_housekeeping.py` 11 例，629 例全绿；实机启动 41s 预热、soul mtime 未变、根目录 0 垃圾 |
| 2026-11-25 | UI：启动静默（BootBuffer）+ 图标改 ICO + 两处小 bug | ￥0（沿用余额） | ￥0.10（会话估算，本地 ￥0） | ￥28.85 | 启动期「系统/MOD」日志收进缓冲，预热后只留一行「✅ Aster 就绪 · Aster 3.5B v0.1.0-next · 4 个 MOD · 启动 43s」，明细进工具栏「📋 启动」；`_icon_path()` 优先 ICO，`make_icons.py` 小尺寸改「描边优先」（16px 从 0 黑像素到有黑边）；`init_env` 跨线程 `backend_var.set` 改走 `_ui_call`；`brain_label()` 兼容字典型身份牌并一次性压成字符串（状态栏不再印 `{...}`）；645 例全绿；实机 43~44s 预热后输出摘要，根目录 0 `.bak`/`.tmp` |
| 2026-11-25 | 导入/启用反馈 + 启动成功文案 + 图标再优化 + 桌面图标 | ￥0（沿用余额） | ￥0.15（会话估算，本地 ￥0） | ￥28.70 | 用隔离 home 跑通「导入大脑 / 启用 MOD」两条成功提示（`✅ 大脑导入成功：已记住引擎目录 …（模型 aster-3b-next-beta…）`、`🟢 已启用 lang（1 条命令可用）`）与失败提示；`import_brain` 认 121 布局（models\\ 与 engine\\ 平级）与「应用根目录」，单个 gguf 顺手记 engine_dir；启动摘要改「✅ Aster 启动成功 · Aster 3.5B v0.1.0-next · 4 个 MOD · 用时 42s（明细见工具栏「📋 启动」）」；`brain_title()` 按实际模型文件说身份；用户动作（发指令、MOD 面板、引擎重启、/导入大脑）立即收口；ICO 阈值收紧 + 硬切半透明、≤128 走「描边优先」；653 例全绿；实机 20s 就绪 / 42s 预热；桌面 lnk 图标指向 `D:\AsterAI\assets\AsterAI.ico,0` |
| 2026-11-25 | 修「ico 显示白图标」：小尺寸帧改用 DIB | ￥0（沿用余额） | ￥0.10（会话估算，本地 ￥0） | ￥28.60 | 根因：ico 里 16/24/32/48/64/128 全写 PNG 压缩帧，Windows 图标解析器不认（`new Icon(path,32,32)` 抛「参数 picture 必须是可用作 Icon 的图片」）→ 桌面/标题栏白图；`tools\make_icons.py` 新增 `_bmp_frame()`（BITMAPINFOHEADER + 32bpp XOR + 1bpp AND 掩码），只 256 用 PNG，ico 112,171 B；System.Drawing 复核 16/24/32/48 中心黄 α=255、角透明；新增测试钉住「小帧不得是 PNG」；已同步运行区并刷图标缓存 |
| 2026-11-25 | 校准粮仓余额（用户指令） | - | ￥0 | ￥25.00 | 前值 ￥28.60 → 用户校准为 ￥25（含会话后消耗，峰 1 谷 0.5） |
| 2026-11-25 | 重打 dist（v1.0.7-beta）+ exe 冒烟 | ￥1（接续） | ￥0.15（会话估算，本地 ￥0） | ￥24.85 | APP_VERSION 1.0.6-beta → 1.0.7-beta（README/NOTICE/CHANGELOG 同步）；`tools\package.py` onedir 构建 + zip：`dist\AsterAI-v1.0.7-beta.zip` 26.7 MB / 1094 条 / testzip OK；exe 图标 System.Drawing 复核中心 A=255 R=255 G=255 B=0（黄星，不再是白图）；冻结 exe 在隔离 home 里跑通：`🌟 Aster AI v1.0.7-beta 已启动`、首次自动建 soul/memory/db、无脑时给指路、`✅ Aster 启动成功 · … · 用时 1s`；PYZ 内含 html.parser / xml.etree.ElementTree / email.utils / concurrent.futures / gzip / ntplib；`test_version` 改成「格式 + CHANGELOG 有这版」不再钉死版本号；654 例全绿 |
| 2026-11-25 | 修「白图标」：窗口图标 + 快捷方式排查 | ￥0.5（接续） | ￥0.50（会话估算） | ￥24.35 | 窗口图标根因：iconbitmap(default=ico) 只设「以后新建窗口的默认图标」，且空参数那次是 Tk 的*查询*，两处都让 WM_GETICON 保持 0 → 改为先 iconbitmap(ico) 设当前窗口、成功就不用 iconphoto（512 PNG 现场缩 16/24 会发虚）；探针 probe_icon_timing.py 证明 iconphoto/default= 都拿不到 WM_GETICON；快捷方式白图标已定位到「.lnk 的 IconLocation 指向 .ico 时不解析」：IShellItemImageFactory 渲染 Aster_AI.lnk = 中心 (250,250,250) 空白页，而同一 ico 文件、SHGetFileInfo、ExtractIconEx、SHDefExtractIcon 全部正常画出黄星；换目标(notepad)、换新名字、换新 ico 路径都仍是空白，指向 shell32.dll,3 则正常 → 未收口，待下一步 |
| 2026-11-25 | 白图标收口：桌面快捷方式图标 | ￥0（接续） | ￥0.05（会话估算） | ￥24.30 | 根因：`.ico` 在非系统盘（D:）时 Explorer 不解析 `.lnk` 的 `IconLocation`（同一文件放 `%LOCALAPPDATA%` 就正常；`SHGetFileInfo`/`ExtractIconEx`/`SHDefExtractIcon` 全正常，只有快捷方式那条路失败）→ `tools\fix_desktop_icon.py` 把 ico 复制到 `C:\Users\22685\AppData\Local\AsterAI\AsterAI.ico` 并重建桌面快捷方式，`IShellItemImageFactory` 复核中心 (255,255,0)、黄像素 268；窗口图标改为 `iconbitmap(ico)` 设当前窗口；655 例全绿；运行区 `agent_gui.py` / `assets\AsterAI.ico` sha 一致 |
| 2026-11-25 | 归档：导出今日会话 + 写当天总结 | ￥0（接续） | ￥0.05（会话估算） | ￥24.25 | `tools\witness.py --export 9b546c7f` 导出 514,655 B 到 `docs\history\2026-11-25-9b546c7f.md`；新写 `docs\history\2026-11-25-总结.md`（当天做了什么 / 四条教训 / 结束状态表 / 明天接着做）；`INDEX.md` 补一行；655 例全绿，`verify_runtime --root D:\AsterAI --skip-smoke` 仍 exit 0 |
| 2026-11-27 | 同步 gitee：v1.0.6「工业长城」发布（本体与模型分开发布） | ￥0.3（方案 1） | ￥0.10（会话估算，本地 ￥0） | ￥24.15 | APP_VERSION 1.0.7-beta → 1.0.6；CHANGELOG 顶部改 v1.0.6 (2026-11-27) · 工业长城 · 第一代 Demo 版并标注自举第一代 NEXT-beta；新增 docs/releases/2026-11-27-v1.0.6.md 与 gitee 发布正文；dist 重打 AsterAI-v1.0.6.zip 26.9 MB / 1098 条 / 无 gguf；`main` fast-forward 4c49167→e9c5bd7 已推 gitee，tag v1.0.6 已推（v1.0.6-beta 保留）；本机 schannel 报 SEC_E_NO_CREDENTIALS，改用 -c http.sslBackend=openssl + 完整权限推送成功；Release 附件待用户在网页端上传 |
| 2026-11-27 | 同步 GitHub：main + 发布标签 | ￥0.4（接续） | ￥0.05（会话估算，本地 ￥0） | ￥24.10 | TCP 443 实测已通（`Test-NetConnection github.com` = True），用 `-c http.sslBackend=openssl` + 完整权限直接推：`7956e45..639d11a main -> main`，补推 `v1.0.3-beta`/`v1.0.6-beta`/`v1.0.6`（`v1.0.5-beta` 早已在）；两仓远端核对 main 均 = `639d11a`、tag `v1.0.6` = `337ee13`；GitHub Release 附件上限 2 GB < 模型 2.16 GB，模型仍走网盘 |
| 2026-11-27 | 模型分发改走「git 平台附件分卷」+ 查证平台限制 | ￥0（额度未给，仅本地） | ￥0（本地零云端） | ￥24.10 | 查证：普通 git 单文件 > 100 MB 被拒；GitHub LFS 单文件上限 2 GB 且免费额度 1 GB（2.16 GB 装不下）；GitHub Release 单附件 < 2 GiB、总量不限 → 可行；Gitee Release 单附件 100 MB、总量 1 GB → 不可行。新增 `tools\split_model.py`（流式切分 + 每卷 sha256 + manifest + ASCII/CRLF join.bat），已切 2 卷各 1,082,320,848 B，拼接后 sha256 复核 = 源文件 `3b2399f8…`；文档 `docs\releases\模型分发方案.md` 补第四节、发布正文改为「魔搭推荐 + GitHub 分卷兜底」 |
| 2026-11-27 | GitHub 同步补齐 + 镜像加速实测 | ￥0（额度未给，仅本地） | ￥0（本地零云端） | ￥24.10 | 网络恢复后重试成功：GitHub `e26ab7c..7d1d4c8 main -> main`，两仓与本地均 = `7d1d4c8`；镜像实测（Python OpenSSL，`Invoke-WebRequest` 走 schannel 会误报）：`gh-proxy.com` 200 可用，`ghfast.top`/`ghproxy.net`/`kkgithub.com`/`bgithub.xyz` 超时，`gitclone.com` 只代理 clone；结论「上传只做一次（GitHub Release 附件 + 魔搭），国内下载走 gh-proxy 前缀」，镜像不能用于推送；文档补第六～八节 |
| 2026-11-27 | 模型分发：发布脚本 + 匿名网盘实测 + 一步到位文档 | ￥1（m11915） | ￥0.10（会话估算，本地 ￥0） | ￥24.00 | 新增 	ools\publish_release.py（GitHub API 建发行版 + 流式传 7 个附件 + gh-proxy 校验，token 只走环境变量）与 	ests	est_publish_release.py（10 例）；匿名通道全部实测不通（temp.sh 404 / 0.23 MB/s、litterbox 412、gofile api 重置、0x0.st 500、bashupload DNS、transfer.sh 超时、file.io 只准下一次）；上行实测 2.07 MB/s → 2.16 GB 约 18 分钟；新增 docseleases\发布-一步到位.md；665 例全绿 |
| 2026-11-27 | 7z 整包（本体 + 模型一个文件） | ￥1（m11915） | ￥0.05（会话估算） | ￥23.95 | 新增 	ools/make_bundle_7z.py（硬链接暂存 + 7z -mx0 + 可选分卷）与 	ests/test_bundle_7z.py 5 例；生成 dist/AsterAI-v1.0.6-full.7z 2,192,888,454 B，SHA256 d88b9bb9…c4d6；7z t 完整性通过，包内 5 文件（含启动说明）；670 例全绿 |
