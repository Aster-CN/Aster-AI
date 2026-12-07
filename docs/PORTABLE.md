# 便携版（Portable）与「可搬移」约定

AsterAI 不做安装包。发布形态是**一个目录，双击 `启动.bat` 就能用**；整目录拷到别的盘、别的机器仍然有效，第一次启动会自己补齐数据并预热大脑。

## 一、目录长什么样

```
AsterAI/
  app/        主体 agent_gui.py、mods/、assets/、docs/、tools/
  engine/     llama-server.exe + DLL + cuda_v13 + models\aster-3b-v1.0.0.q4_K_M.gguf
  data/       aster_soul.json（灵魂）、aster_memory.json（记忆）、aster_cloud.db（SQL 记忆库）
  启动.bat    设 ASTER_HOME=data、ASTER_ENGINE_DIR=engine，再起 app\agent_gui.py
  VERSION.txt / README-便携版.md
```

生成方式（可重复运行，覆盖同名文件）：

```powershell
python -B tools\make_portable.py --out D:\AsterAI-portable `
    --engine D:\office\lab\engines\next --data-from D:\office\lab\homes\_next_home
```

加 `--no-data` 则只带空壳（第一次启动才建灵魂与记忆）。

## 二、为什么能「拷走就用」：路径规则

| 规则 | 说明 |
|---|---|
| soul 里不写绝对路径 | `model_path` / `engine_dir` / `brain.engine_dir` 都存相对 **HOME_DIR**（`data\`）的写法，如 `..\engine\models\aster-3b-v1.0.0.q4_K_M.gguf` |
| 解析顺序 | 环境变量 `ASTER_ENGINE_DIR`（最高）→ `soul["engine_dir"]` → `data\engine` → `app\engine` |
| 记的模型不见了 | 先按 `soul["brain"]["model"]` 的文件名在 `engine\models` 里找；还找不到才按目录里其它模型继续，并**在日志里点明**（不会静默退回旧底座） |
| 旧底座命名 | 旧 Qwen2.5 3B 曾叫 `aster-3b-qwen25-legacy.q4_K_M.gguf`；**2026-11-29 已按用户要求连同原始 Qwen 底座一并清除**，不再有这条兜底 |
| 一次性迁移 | `python -B tools\migrate_relative.py --home <目录>` 先预演，加 `--apply` 才写（写前自动备份 soul） |

检查一个目录是否可搬移：

```powershell
python -B tools\verify_runtime.py --root <目录> --skip-smoke
# 末尾会打：「[便携] ✅ soul 里没有绝对路径（整目录可拷走）」
```

## 三、第一次启动会发生什么

1. `ensure_home_files()` 检查 `data\`：缺灵魂、缺记忆、缺 SQL 库就各补一份默认值（已有文件绝不覆盖）；
2. `apply_brain_paths()` 按相对路径找回大脑；
3. `require_brain()` 判态：有脑→本地；无脑但有云端 key→降级云端并标注；都没有→本体照常打开，可 `/导入大脑`；
4. 引擎预热（独显约 20~45 秒；核显/CPU 首条更慢，之后约 1 秒/句）。

## 四、换大脑、换机器

- 换大脑：把新 `.gguf` 放进 `engine\models\`，应用里 `/导入大脑 <目录或 gguf>`（会写成相对路径），重启生效；
- 回火种：旧 Qwen 兜底已清除（2026-11-29）；要回退版本，把对应 GGUF 放进 `models\` 再用 `/导入大脑` 指过去，
  原生火种在 `D:\office\AsterAI\_train\SEED\aster-41l`（只读，可重新转换量化）；
- 换机器：整目录拷贝 → 双击 `启动.bat`；没有独立显卡时 `set ASTER_PROFILE=igpu`（或 `low`）；
- 手机上不跑这包：见 `docs/architecture/121mL.md`（3.5B Q4 不适合手机内存，mL 线从 Q3_K_M 起步）。

## 五、不做什么

不写注册表、不建开始菜单项、不请求管理员权限、不在系统目录留文件；`data\` 之外不留运行状态。
