# 语言兼容 mod（lang）

给 121 主体（P 线）与未来的 121mL 宿主共用的一份「语言判断 + 回答语言约定」。

## 端口契约（v1，稳定）

主体只走统一调用口：`ModManager.api("lang", "<action>", **kwargs)`，
或用 `ModContext.ask_mod("lang", "<action>", **kwargs)`（同一个实现）。

| action | 入参 | 返回 | 说明 |
|---|---|---|---|
| `detect` | `text` | `{"code","name","confidence","supported"}` | `code` 为 `"zh"`/`"en"`/`""`（不确定） |
| `directive` | `lang` | `{"lang","text"}` | 要注入 system 的一句要求；中文/未知返回空串 |
| `check` | `reply`, `lang` | `{"ok","reason"}` | 回答语言是否符合约定 |
| `status` | — | `{"version","api","supported","rules"}` | 版本与规则文本 |

约定：

1. **不抛异常给调用方**：内部兜底成空结果；主体拿不到结果就按默认（中文）走。
2. **不碰 prompt、不碰网络、不写记忆**：只做判断，改不改 system 由主体决定。
3. **返回永远是 dict**：主体会校验类型，不是 dict 当失败处理。

## 规则

- 汉字 ≥2 且不少于拉丁字母 → 中文；
- 拉丁字母 ≥3 且大于汉字两倍 → English；
- 表情、数字、单词、只喊名字（`Aster`）不猜，保持默认；
- 名字混在中文里（`你好，Aster`）判中文。

## 命令

- `/语言`：列出支持的语言、判定规则，并判一次刚才那句话。

## 启用

`aster_soul.json` 的 `mods.enabled` 里要有 `"lang"`；没有就只按默认语言处理，
不会报错也不会拖慢启动（主体每次调用失败会记一行日志）。

## 扩展新语言

在 `main.py` 的 `SUPPORTED` 里加一条、在 `detect()` 加判定分支、
在 `directive()` 加一句要求，再补 `tests/test_lang_support.py` 的用例。
`api` 版本号只在**返回形状变化**时才改；新增语言不算破坏兼容。
