# -*- coding: utf-8 -*-
"""locate MOD（地理定位）与 MOD 间调用（ctx.ask_mod）。"""
import importlib.util
import json
import os
import shutil
import unittest
import uuid
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCATE = os.path.join(HERE, "mods", "locate", "main.py")
NETREAD = os.path.join(HERE, "mods", "net_read", "main.py")

spec = importlib.util.spec_from_file_location("locate_mod", LOCATE)
loc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loc)

spec2 = importlib.util.spec_from_file_location("net_read_locate", NETREAD)
net = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(net)

OK = {"status": "success", "city": "昆明", "regionName": "云南", "country": "中国",
      "lat": 25.03, "lon": 102.71, "timezone": "Asia/Shanghai", "query": "1.2.3.4"}
BAD = {"status": "fail", "message": "reserved range"}


def _tmpdir(tag):
    """Windows 的 tempfile.mkdtemp 会建出「仅所有者」的目录，sqlite/open 会 PermissionError，
    所以测试统一落在仓库内的 .testtmp 下（与 test_local_tuning.py 同一约定）。"""
    base = os.path.join(HERE, ".testtmp")
    path = os.path.join(base, f"{tag}_{uuid.uuid4().hex[:8]}")
    os.makedirs(path, exist_ok=True)
    return path


class Net:
    def __init__(self, payloads=(), fail=False):
        self.payloads = list(payloads)
        self.fail = fail
        self.urls = []

    def get(self, url, timeout=10, max_bytes=400000, headers=None):
        self.urls.append(url)
        if self.fail:
            raise RuntimeError("网络挂了")
        if not self.payloads:
            raise RuntimeError("没有更多假数据了")
        body = self.payloads.pop(0)

        class R:
            status_code = 200
            headers = {"Content-Type": "application/json"}
            text = json.dumps(body, ensure_ascii=False)
        return R()


class Ctx:
    def __init__(self, payloads=(), fail=False, settings=None, data=None):
        self.settings = dict(settings or {"ttl_hours": 6, "timeout": 6})
        self.net = Net(payloads, fail=fail)
        self.data_dir = data or _tmpdir("locate")
        self.logs = []

    def log(self, tag, msg=""):
        self.logs.append((tag, msg))


class LocateTest(unittest.TestCase):
    def tearDown(self):
        for attr in list(vars(self).values()):
            if isinstance(attr, Ctx):
                shutil.rmtree(attr.data_dir, ignore_errors=True)

    def test_parses_and_caches(self):
        ctx = Ctx([OK])
        first = loc.locate(ctx)
        self.assertTrue(first["ok"])
        self.assertEqual(first["city"], "昆明")
        self.assertEqual(first["tz"], "Asia/Shanghai")
        self.assertFalse(first["cached"])
        second = loc.locate(ctx)
        self.assertTrue(second["ok"])
        self.assertTrue(second["cached"])
        self.assertEqual(len(ctx.net.urls), 1)   # 第二次命中缓存，不再发请求

    def test_fails_without_city(self):
        ctx = Ctx([BAD])
        r = loc.locate(ctx)
        self.assertFalse(r["ok"])
        self.assertIn("error", r)

    def test_network_down_uses_stale_cache(self):
        ctx = Ctx([OK])
        loc.locate(ctx)
        # 把缓存时间改到很久以前，让它过期
        path = loc._cache_file(ctx)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        data["ts"] = 0
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        ctx.net.fail = True
        r = loc.locate(ctx)
        self.assertTrue(r["ok"])
        self.assertTrue(r["stale"])
        self.assertEqual(r["city"], "昆明")

    def test_api_city_shape(self):
        ctx = Ctx([OK])
        hit = loc.api_city(ctx)
        self.assertEqual(hit.get("city"), "昆明")
        self.assertNotIn("ok", hit)

    def test_command_reports_and_clears_cache(self):
        ctx = Ctx([OK])
        res = loc.command(ctx, "/定位", "")
        self.assertIn("昆明", res["context"])
        self.assertIn("ip-api.com", res["context"])
        self.assertTrue(os.path.exists(loc._cache_file(ctx)))
        out = loc.command(ctx, "/定位清缓存", "")
        self.assertIn("已清掉", out["note"])
        self.assertFalse(os.path.exists(loc._cache_file(ctx)))

    def test_command_error_when_unlocatable(self):
        ctx = Ctx([BAD])
        res = loc.command(ctx, "/定位", "")
        self.assertIn("error", res)


class FakeManager:
    """只实现 ask_mod 用得到的那几样：records / is_enabled / _call。"""

    def __init__(self, records, enabled=("locate",)):
        self.records = records
        self._enabled = set(enabled)

    def is_enabled(self, mid):
        return mid in self._enabled

    def _call(self, mid, fn, *args, timeout=None, **kwargs):
        return fn(*args, **kwargs)


class AskModTest(unittest.TestCase):
    def _ctx(self, mgr):
        from agent_gui import ModContext
        tmp = _tmpdir("askmod")
        self.addCleanup(shutil.rmtree, tmp, True)
        return ModContext("net_read", tmp, tmp, {}, ["net"], lambda *a: None,
                          lambda: {}, "x.db", mods_getter=lambda: mgr)

    def test_calls_api_function(self):
        fake_locate = mock.Mock()
        fake_locate.api_city = lambda ctx: {"city": "玉溪"}
        mgr = FakeManager({"locate": {"module": fake_locate, "ctx": None}})
        self.assertEqual(self._ctx(mgr).ask_mod("locate", "city"), {"city": "玉溪"})

    def test_missing_mod_raises(self):
        mgr = FakeManager({})
        with self.assertRaises(Exception):
            self._ctx(mgr).ask_mod("locate", "city")

    def test_disabled_mod_raises(self):
        mgr = FakeManager({"locate": {"module": mock.Mock(), "ctx": None}}, enabled=())
        with self.assertRaises(Exception):
            self._ctx(mgr).ask_mod("locate", "city")

    def test_missing_action_raises(self):
        from types import SimpleNamespace
        mgr = FakeManager({"locate": {"module": SimpleNamespace(), "ctx": None}})
        with self.assertRaises(Exception):
            self._ctx(mgr).ask_mod("locate", "city")


class NetReadUsesLocateTest(unittest.TestCase):
    def test_prefers_locate_mod(self):
        ctx = Ctx()
        ctx.ask_mod = lambda mid, action: {"city": "玉溪"} if (mid, action) == ("locate", "city") else {}
        self.assertEqual(net._ip_city(ctx), "玉溪")
        self.assertEqual(ctx.net.urls, [])       # 问到了就不再自己发请求

    def test_falls_back_when_locate_missing(self):
        ctx = Ctx([{"status": "success", "city": "昆明"}])

        def boom(mid, action):
            raise RuntimeError("没有 locate")
        ctx.ask_mod = boom
        self.assertEqual(net._ip_city(ctx), "昆明")
        self.assertEqual(len(ctx.net.urls), 1)

    def test_falls_back_when_locate_empty(self):
        ctx = Ctx([{"status": "success", "city": "昆明"}])
        ctx.ask_mod = lambda mid, action: {}
        self.assertEqual(net._ip_city(ctx), "昆明")


if __name__ == "__main__":
    unittest.main()
