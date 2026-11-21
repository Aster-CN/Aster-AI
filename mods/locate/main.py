"""定位 MOD（地理定位）：问一句「我在哪」，给出城市、省份、时区与坐标。

两种用法：

- 给用户：`/定位` 说清楚当前位置；`/定位清缓存` 换网络后手动刷新。
- 给别的 MOD：`ctx.ask_mod("locate", "city")` → `{"city": "昆明", "tz": "Asia/Shanghai", ...}`。
  net_read 问天气、时间类问题没有城市时，就靠这个补默认地点。

数据来源 ip-api.com（免费、无需 key，只走 http）。结果缓存 ``ttl_hours`` 小时（默认 6），
免得多问一句就多发一次请求；接口挂了会退回上次的结果并标注「缓存」。
"""

import json
import os
import time

API = ("http://ip-api.com/json/?lang=zh-CN"
       "&fields=status,country,regionName,city,lat,lon,timezone,query")
DEF_TTL = 6 * 3600


def _ttl(ctx):
    try:
        hours = float((ctx.settings or {}).get("ttl_hours", 6))
    except (TypeError, ValueError):
        hours = 6
    return max(0.0, hours) * 3600


def _timeout(ctx):
    try:
        return max(2.0, float((ctx.settings or {}).get("timeout", 6)))
    except (TypeError, ValueError):
        return 6.0


def _cache_file(ctx):
    return os.path.join(ctx.data_dir, "locate.json")


def _read_cache(ctx, ttl=None):
    """读缓存；ttl 为 0 表示「过期也能用」（接口失败时的兜底）。"""
    try:
        with open(_cache_file(ctx), "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return None
    if not isinstance(data, dict) or not data.get("city"):
        return None
    if ttl is None:
        ttl = _ttl(ctx)
    if ttl and time.time() - float(data.get("ts") or 0) > ttl:
        return None
    return data


def _write_cache(ctx, data):
    try:
        os.makedirs(ctx.data_dir, exist_ok=True)
        path = _cache_file(ctx)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(path + ".tmp", path)
    except Exception as e:
        ctx.log("locate", f"定位缓存写不进去（不影响本次结果）：{e}")


def _parse(data):
    if str(data.get("status") or "") != "success":
        return None
    city = str(data.get("city") or "").strip()
    if len(city) < 2:
        return None
    out = {
        "ok": True,
        "city": city,
        "region": str(data.get("regionName") or "").strip(),
        "country": str(data.get("country") or "").strip(),
        "lat": data.get("lat"),
        "lon": data.get("lon"),
        "tz": str(data.get("timezone") or "").strip(),
        "ip": str(data.get("query") or "").strip(),
        "ts": time.time(),
        "cached": False,
    }
    return out


def locate(ctx, use_cache=True):
    """定位一次。成功：``{"ok": True, "city": ..., "tz": ...}``；失败：``{"ok": False, "error": ...}``。"""
    if use_cache:
        hit = _read_cache(ctx)
        if hit:
            out = dict(hit)
            out["ok"] = True
            out["cached"] = True
            return out
    try:
        resp = ctx.net.get(API, timeout=_timeout(ctx), max_bytes=65536)
        data = json.loads(resp.text or "{}")
    except Exception as e:
        stale = _read_cache(ctx, 0)
        if stale:
            out = dict(stale)
            out.update(ok=True, cached=True, stale=True)
            ctx.log("locate", f"定位接口失败（{type(e).__name__}: {e}），用上次结果：{out.get('city')}")
            return out
        ctx.log("locate", f"定位失败：{type(e).__name__}: {e}")
        return {"ok": False, "error": f"定位失败：{e}"}
    out = _parse(data if isinstance(data, dict) else {})
    if not out:
        ctx.log("locate", f"定位接口没给城市：{str(data)[:120]}")
        return {"ok": False, "error": "定位接口没给出城市"}
    _write_cache(ctx, out)
    return out


def api_city(ctx):
    """给别的 MOD 的接口：只要城市与时区，失败返回空 dict（调用方自己兜底）。"""
    r = locate(ctx)
    if not r.get("ok"):
        return {}
    keys = ("city", "region", "country", "tz", "lat", "lon", "cached")
    return {k: r.get(k) for k in keys if r.get(k) not in (None, "")}


def _describe(r):
    bits = [str(r.get("city") or "")]
    region = str(r.get("region") or "").strip()
    country = str(r.get("country") or "").strip()
    if region and region != bits[0]:
        bits.append(region)
    if country:
        bits.append(country)
    where = "，".join([b for b in bits if b])
    text = f"你现在在{where}"
    if r.get("tz"):
        text += f"（时区 {r['tz']}）"
    if r.get("cached"):
        text += "，这行是缓存的定位结果"
    return text + "。"


def setup(ctx):
    ctx.log("locate", "地理定位 MOD v1.0.0 就绪（ip-api，缓存 %d 小时）"
            % int(_ttl(ctx) // 3600))


def command(ctx, name, arg):
    if name == "/定位清缓存":
        try:
            os.remove(_cache_file(ctx))
            ctx.log("locate", "定位缓存已清掉")
        except FileNotFoundError:
            pass
        except Exception as e:
            ctx.log("locate", f"清缓存失败：{e}")
        return {"note": "已清掉定位缓存，下次问位置会重新查。"}
    if name == "/定位":
        r = locate(ctx)
        if not r.get("ok"):
            return {"error": f"没定位到：{r.get('error') or '接口没给结果'}",
                    "note": "定位失败，稍后再试一次。"}
        lat, lon = r.get("lat"), r.get("lon")
        ctx.log("locate", f"定位到 {r.get('city')}（缓存={bool(r.get('cached'))}）")
        context = (f"【定位】{_describe(r)}"
                   f"坐标 {lat}, {lon}（数据来源：ip-api.com）")
        return {"context": context,
                "note": f"已定位到 {r.get('city')}" + ("（缓存）" if r.get("cached") else "")}
    return None
