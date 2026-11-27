# 工业长城 · AsterAI 第一代 Demo 版：自举模型 NEXT-beta 诞生

> 发布正文（可直接粘贴到 Gitee / GitHub 的 Release 描述）

## 这一版是什么

AsterAI 第一代 Demo 版。和之前所有版本最大的不同：**内置大脑换成了 Aster 自己飞轮训练出来的第一代 NEXT-beta**，
不再是「外部通用底座 + 本地记忆 + mod」的组合，而是「121 骨架 + 自举大脑 + mod 层」（121-BM）。

- 大脑：`Aster 3.5B v0.1.0-next · powered by Aster NEXT-beta`
- 参数量：3.47B（41 层，SOLAR 式层复制到 41 层后再训）
- 量化：Q4_K_M，2,164,641,696 字节（2064.36 MB）
- SHA256：`3B2399F85289332226A32A6940CB7330E7930F8A84008123722A0188CBCAD4B2`

## 为什么模型和本体分开

模型 2.16 GB，塞进仓库和安装包都不合适，所以**分开发布**：

| 发布物 | 大小 | 说明 |
|---|---|---|
| `AsterAI-v1.0.6.zip` | 26.9 MB | 应用本体：源码 + mod + 图标 + 文档，**不含模型**；SHA256 `029FC907513627CFD3E429A912C5A375D5BB69FC9098F47817A6E0B5FE61017B` |
| `aster-3b-next-beta.q4_K_M.gguf` | 2.16 GB | 自举大脑，单独下载（网盘链接见下），校验 SHA256 后再放 |
| `AsterAI-DEMO-v0.1.0-next.zip`（可选） | 2,730.6 MB | 便携整包：应用 + 模型 + 示范数据，给不想装环境的人 |

模型放哪：`<运行区>\models\aster-3b-next-beta.q4_K_M.gguf`（推荐）或 `<运行区>\engine\models\`；
引擎（`llama-server.exe` + DLL）放 `<运行区>\engine\`。拿不到模型也能启动，用 `/导入大脑` 线下补或填云端 key 降级。

**模型下载（推荐，一条命令）：** https://www.modelscope.cn/models/AsterAI/Aster-3B-NEXT-beta
**备用（国际）：** https://huggingface.co/AsterAI/Aster-3B-NEXT-beta
**没有网盘也能拿（GitHub Release 分 2 卷）：** 本页附件里的 `.part1` + `.part2`，
两卷放同一文件夹，双击 `AsterAI-v1.0.6.zip` 相邻的 `aster-3b-next-beta.q4_K_M.gguf.join.bat`
（等价于 `copy /b part1+part2 全名`），再 `certutil -hashfile ... SHA256` 校验。

```
part1  SHA256 447b7d3cca23a4aa545843a4dc0e876f683ed391ae6287acaacb5ee67154d573  (1,082,320,848 字节)
part2  SHA256 69d6070101d067a54772fe7e11eb34aa30a887403f7642e2082c8b0e480620be  (1,082,320,848 字节)
合并后 SHA256 3B2399F85289332226A32A6940CB7330E7930F8A84008123722A0188CBCAD4B2  (2,164,641,696 字节)
```

应用包 `AsterAI-v1.0.6.zip`（26.9 MB，不含模型）也在本页附件；
模型放进 `<运行区>\models\` 即可，引擎放 `<运行区>\engine\`。

## 相对上一个 tag 的变化

- **启动静默**：十几条启动日志收进缓冲，预热结束只出一行
  `✅ Aster 启动成功 · Aster 3.5B v0.1.0-next · 4 个 MOD · 用时 Ns（明细见工具栏「📋 启动」）`；`⚠️/❌` 照常即时显示。
- **导入/启用当场回应**：预热期间发指令、开 MOD 面板、`/导入大脑`、点「引擎」都会立刻收口，反馈不会被吞。
- **导入大脑认新布局**：`models\` 与 `engine\` 平级、以及「应用根目录 + engine 子目录」两种摆法都能认。
- **图标修好**：窗口/任务栏用 ICO（小尺寸帧写 DIB）；桌面快捷方式白图标的根因是「`.ico` 放在非系统盘时 Explorer 不解析 `IconLocation`」，用 `tools\fix_desktop_icon.py` 把副本放进 `%LOCALAPPDATA%\AsterAI\` 解决。
- **便携 + 可搬移**：soul 存相对路径，整个目录可以拷走；首次启动自动补齐 soul/memory/db。
- **运行区干净**：`.bak` 归位 `_backups\auto\`、内容没变不重写灵魂、根目录只留应用关联文件。
- 测试：`655 tests OK (skipped=3)`。

## 怎么跑起来

1. 解压 `AsterAI-v1.0.6.zip` 到任意目录（别放 `Program Files`，那里只读，应用会降级为只读模式）。
2. 把 `engine\` 和 `models\aster-3b-next-beta.q4_K_M.gguf` 放进同一目录。
3. 双击 `启动.bat`。首次启动初始化数据并预热，约 40 s。
4. 想进开始菜单：`python tools\fix_desktop_icon.py`。

## 已知短板（如实写）

人称、自我模型、记性（内部评测 4/10）、通用知识仍明显弱于云端模型。
它的定位是**离线可用、语气与人格稳定、不出戏**的本地大脑，不是「什么都知道」。

---

**署名**：第一署名（理论开发者 / AsterAI 之父）Aster-ded（Aster）；第二署名（代码开发支持）DSH Agent。
