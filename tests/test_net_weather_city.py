# -*- coding: utf-8 -*-
"""net_read：天气地名解析、IP 兜底与新闻文章页判定。"""
import importlib.util
import json
import os
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(HERE, "mods", "net_read", "main.py")

spec = importlib.util.spec_from_file_location("net_read_city", MOD)
net = importlib.util.module_from_spec(spec)
spec.loader.exec_module(net)

GEO = {"results": [{"name": "玉溪", "latitude": 24.35, "longitude": 102.54}]}
FC = {"daily": {"time": ["2026-11-21", "2026-11-22", "2026-11-23"],
                "weather_code": [61, 80, 3],
                "temperature_2m_max": [16.0, 17.0, 18.0],
                "temperature_2m_min": [9.0, 12.0, 11.0],
                "precipitation_probability_max": [100, 60, 20]}}
IP = {"status": "success", "country": "中国", "regionName": "云南", "city": "昆明"}


class Net:
    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.urls = []

    def get(self, url, timeout=10, max_bytes=400000, headers=None):
        self.urls.append(url)
        if not self.payloads:
            raise RuntimeError("没有更多假数据了")
        body = self.payloads.pop(0)

        class R:
            status_code = 200
            text = json.dumps(body, ensure_ascii=False)
            headers = {"Content-Type": "application/json"}
        return R()


class Ctx:
    def __init__(self, payloads=()):
        self.settings = {}
        self.net = Net(payloads)
        self.logs = []

    def log(self, tag, msg=""):
        self.logs.append((tag, msg))


class CityNameTest(unittest.TestCase):
    def test_strips_verbs_and_city_suffix(self):
        self.assertEqual(net._city_name("看看玉溪市的天气"), "玉溪")
        self.assertEqual(net._city_name("Aster，帮我查查明天北京的天气"), "北京")
        self.assertEqual(net._city_name("帮我看看后天上海的天气"), "上海")
        self.assertEqual(net._city_name("玉溪市天气"), "玉溪")

    def test_keeps_small_place_name(self):
        self.assertEqual(net._city_name("靠山屯的天气"), "靠山屯")

    def test_no_city_when_only_weather_words(self):
        for text in ("今天天气怎么样", "明天天气", "Aster，今天天气怎么样", "今天几度"):
            self.assertEqual(net._city_name(text), "", text)


class WeatherIpFallbackTest(unittest.TestCase):
    def test_no_city_uses_ip_location(self):
        ctx = Ctx([IP, GEO, FC])
        out = net._weather_pipeline(ctx, "今天天气怎么样")
        self.assertIsNotNone(out)
        self.assertIn("ip-api.com", ctx.net.urls[0])
        self.assertIn("玉溪", out["context"])
        self.assertIn("按 IP 定位", out["note"])
        self.assertIn("按你的网络位置", out["context"])

    def test_ip_lookup_failure_returns_none_and_logs(self):
        ctx = Ctx([])
        self.assertIsNone(net._weather_pipeline(ctx, "今天天气怎么样"))
        self.assertTrue(any("天气" in m for _t, m in ctx.logs))

    def test_unknown_place_logs_and_returns_none(self):
        ctx = Ctx([{"results": []}])
        self.assertIsNone(net._weather_pipeline(ctx, "看看没有这个市的天气"))
        self.assertTrue(any("地名接口" in m for _t, m in ctx.logs))

    def test_city_is_geocoded_without_suffix(self):
        ctx = Ctx([GEO, FC])
        net._weather_pipeline(ctx, "看看玉溪市的天气")
        self.assertIn("name=%E7%8E%89%E6%BA%AA", ctx.net.urls[0])


class ArticleUrlTest(unittest.TestCase):
    def test_accepts_article_pages(self):
        for url in ("https://www.chinanews.com.cn/gn/2026/11-20/10735417.shtml",
                    "https://news.cctv.com/2026/11/21/ARTI1763600000001.shtml"):
            self.assertTrue(net._looks_like_article(url), url)

    def test_rejects_channel_and_home_pages(self):
        for url in ("https://www.cctv.com/", "https://news.cctv.com/china/",
                    "https://news.cctv.com/default.shtml",
                    "https://www.cctv.com/index.html"):
            self.assertFalse(net._looks_like_article(url), url)


class OutletNewsTest(unittest.TestCase):
    def _run(self, text, results):
        ctx = Ctx()
        with mock.patch.object(net, "_news_from_rss", return_value=([], [])), \
                mock.patch.object(net, "_search", return_value=results):
            return net._news_pipeline(ctx, text)

    def test_named_outlet_topic_is_stripped(self):
        self.assertEqual(net._news_topic("今天的央视新闻"), "")
        self.assertEqual(net._news_topic("今天的新闻"), "")

    def test_channel_page_is_not_passed_off_as_news(self):
        home = [{"title": "新闻频道_央视网(cctv.com)", "url": "https://news.cctv.com/", "snippet": ""}]
        out = self._run("今天的央视新闻", home)
        self.assertIn("error", out)
        self.assertIn("央视网", out["error"])
        self.assertNotIn("【今日新闻】", out.get("context") or "")

    def test_outlet_article_is_accepted(self):
        ok = [{"title": "国常会部署冬季保暖保供", "snippet": "2026-11-21",
               "url": "https://news.cctv.com/2026/11/21/ARTI1763600000002.shtml"}]
        out = self._run("今天的央视新闻", ok)
        self.assertIn("国常会部署冬季保暖保供", out["context"])
        self.assertIn("ARTI1763600000002", out["context"])


if __name__ == "__main__":
    unittest.main()
