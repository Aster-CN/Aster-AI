# -*- coding: utf-8 -*-
"""net_read：天气走 open-meteo 接口（网页多是 JS 渲染，抓正文只剩导航）。"""
import importlib.util
import json
import os
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(HERE, "mods", "net_read", "main.py")

spec = importlib.util.spec_from_file_location("net_read_weather", MOD)
net = importlib.util.module_from_spec(spec)
spec.loader.exec_module(net)

GEO = {"results": [{"name": "北京", "latitude": 39.9, "longitude": 116.4}]}
FC = {"daily": {"time": ["2026-11-20", "2026-11-21", "2026-11-22"],
                "weather_code": [2, 0, 3],
                "temperature_2m_max": [8.0, 5.0, 5.4],
                "temperature_2m_min": [-1.1, -1.4, -2.1],
                "precipitation_probability_max": [0, 10, 0]}}


class Net:
    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.urls = []

    def get(self, url, timeout=10, max_bytes=400000, headers=None):
        self.urls.append(url)
        body = self.payloads.pop(0)

        class R:
            status_code = 200
            text = json.dumps(body, ensure_ascii=False)
            headers = {"Content-Type": "application/json"}
        return R()


class Ctx:
    def __init__(self, payloads):
        self.settings = {}
        self.net = Net(payloads)

    def log(self, *a):
        pass


class NewsPipelineTest(unittest.TestCase):
    """新闻查询要拿具体条目（标题+日期+链接），不是门户首页摘要。"""

    def _run(self, text, results, pages=None):
        ctx = Ctx([])
        asked = []

        def fake_search(c, query, limit=5):
            asked.append(query)
            return results

        def fake_page(c, url, question=""):
            return {"context": (pages or {}).get(url, "")}

        with mock.patch.object(net, "_search", fake_search), \
                mock.patch.object(net, "_pipeline", fake_page):
            out = net._news_pipeline(ctx, text)
        return out, asked

    def test_picks_news_site_with_date(self):
        results = [
            {"title": "国常会部署冬季保暖保供 2026-11-20",
             "url": "https://news.cctv.com/2026/11/20/ARTI1763000000001.shtml",
             "snippet": "2026-11-20 会议指出…"},
            {"title": "某论坛首页", "url": "https://bbs.example.com/", "snippet": ""},
        ]
        out, asked = self._run("今天有什么新闻", results)
        self.assertIn("国常会部署冬季保暖保供", out["context"])
        self.assertIn("2026-11-20", out["context"])
        self.assertIn("来源：https://news.cctv.com/2026/11/20/ARTI1763000000001.shtml",
                      out["context"])
        self.assertIn("要闻", out["note"])
        self.assertEqual(asked[0], "今日新闻")

    def test_topic_news_keeps_topic(self):
        results = [{"title": "台风“桦加沙”登陆广东",
                    "url": "https://www.chinanews.com.cn/gn/2026/11-19/10735001.shtml",
                    "snippet": "2026-11-19"}]
        out, asked = self._run("台风新闻", results)
        self.assertIn("台风 最新", asked[0])
        self.assertIn("桦加沙", out["context"])

    def test_drops_non_news_entries(self):
        results = [{"title": "短", "url": "https://x.example.com/a", "snippet": ""}]
        out, _ = self._run("今天有什么新闻", results)
        self.assertTrue(out.get("error"))

    def test_no_results(self):
        out, _ = self._run("新闻", [])
        self.assertIn("没搜到", out["error"])


class WeatherPipelineTest(unittest.TestCase):
    def test_builds_three_day_block(self):
        ctx = Ctx([GEO, FC])
        out = net._weather_pipeline(ctx, "明天北京天气怎么样")
        self.assertIsNotNone(out)
        self.assertIn("明天 2026-11-21：晴，-1~5℃", out["context"])
        self.assertIn("降水概率 10%", out["context"])
        self.assertIn("open-meteo", out["note"])

    def test_time_prefix_in_city(self):
        ctx = Ctx([GEO, FC])
        out = net._weather_pipeline(ctx, "今天北京天气")
        self.assertIn("北京", out["context"])
        self.assertIn("name=%E5%8C%97%E4%BA%AC", ctx.net.urls[0])

    def test_no_city_returns_none(self):
        self.assertIsNone(net._weather_pipeline(Ctx([]), "明天天气怎么样"))

    def test_api_failure_returns_none(self):
        ctx = Ctx([{"results": []}])
        self.assertIsNone(net._weather_pipeline(ctx, "北京天气怎么样"))


if __name__ == "__main__":
    unittest.main()
