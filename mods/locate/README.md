# 地理定位（locate）

按网络出口判断你在哪座城市——给天气、时间兜底，也可以被别的 MOD 调用。

## 命令

| 指令 | 作用 |
|---|---|
| `/定位` | 说出当前城市、省份、时区与坐标 |
| `/定位清缓存` | 清掉缓存（换网络/挂代理后手动刷新） |

## 给别的 MOD 用

```python
hit = ctx.ask_mod("locate", "city")   # → {"city": "昆明", "tz": "Asia/Shanghai", ...}
```

- 成功：`{"city", "region", "country", "tz", "lat", "lon", "cached"}`
- 失败：`{}`（调用方自己兜底，`ask_mod` 会抛 `ModError`）

`net_read` 问天气又没听出城市时就用它补默认地点；没装/没启用时它自己再按 ip-api 猜一次。

## 数据与缓存

- 来源：`ip-api.com`（免费、无需 key，只走 http），字段 `status,country,regionName,city,lat,lon,timezone,query`
- 缓存：`mods/locate/data/locate.json`，默认 6 小时（`settings.ttl_hours`）
- 接口挂掉时退回上次结果并标注「缓存」，不会因此卡住对话

## 设置

| 键 | 默认 | 说明 |
|---|---|---|
| `ttl_hours` | `6` | 缓存多久 |
| `timeout` | `6` | 请求超时（秒） |

## 隐私说明

定位只发一次 HTTP 请求到 ip-api，不带任何本机信息；结果只写本地缓存文件，
不进 Aster 的记忆库，也不进 `training_pairs`。
