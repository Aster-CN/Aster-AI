# -*- coding: utf-8 -*-
"""web_bridge（兼容接口联网桥）的离线单测：路由、城市识别、RSS、搜索解析。"""

import importlib.util
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

MOD_PATH = os.path.join(ROOT, "mods", "web_bridge.py")

RSS_FIXTURE = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>IT之家</title>
<item><title>第一条新闻</title><link>https://www.ithome.com/1/1.htm</link>
<pubDate>Wed, 18 Nov 2026 08:46:00 +0800</pubDate></item>
<item><title>第二条新闻</title><link>https://www.ithome.com/1/2.htm</link>
<pubDate>Wed, 18 Nov 2026 07:00:00 +0800</pubDate></item>
</channel></rss>""".encode("utf-8")

BING_FIXTURE = """
<li class="b_algo"><h2><a href="https://example.com/a">量子 计算 进展</a></h2>
<p>这是摘要文本，长度肯定超过二十个字符，用来验证解析。</p></li>
<li class="b_algo"><h2><a href="https://example.com/b">第二条</a></h2>
<p>第二条结果的摘要也足够长，用来验证多条结果解析是否正常。</p></li>
"""


def load_mod():
    spec = importlib.util.spec_from_file_location("web_bridge_under_test", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_mod()

    def setUp(self):
        self.calls = []
        m = self.mod
        self._orig = (m._news, m._weather, m._search_reply)
        m._news = lambda t="": self.calls.append("news") or "NEWS"
        m._weather = lambda t: self.calls.append("weather") or "WEATHER"
        m._search_reply = lambda t: self.calls.append("search") or "SEARCH"

    def tearDown(self):
        m = self.mod
        m._news, m._weather, m._search_reply = self._orig

    def test_news(self):
        self.assertEqual(self.mod.handle_command("看看今天的新闻"), "NEWS")
        self.assertEqual(self.calls, ["news"])

    def test_weather_before_news(self):
        self.assertEqual(self.mod.handle_command("北京天气新闻"), "WEATHER")

    def test_search(self):
        self.assertEqual(self.mod.handle_command("帮我查一下量子计算"), "SEARCH")

    def test_url_goes_to_net_read(self):
        self.assertIsNone(self.mod.handle_command("https://example.com 这篇讲了什么"))
        self.assertEqual(self.calls, [])

    def test_smalltalk_ignored(self):
        self.assertIsNone(self.mod.handle_command("今天有点累，陪我聊会儿"))
        self.assertEqual(self.calls, [])

    def test_slash_command_ignored(self):
        self.assertIsNone(self.mod.handle_command("/诊断"))


class TestCity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_mod()

    def test_city_extraction(self):
        cases = {"北京天气": "北京", "查天气：上海": "上海", "上海今天天气": "上海",
                 "帮我看看广州的天气": "广州"}
        for text, city in cases.items():
            self.assertEqual(self.mod._extract_city(text), city, text)

    def test_no_city(self):
        for text in ("今天天气怎么样", "天气如何", "现在几度"):
            self.assertEqual(self.mod._extract_city(text), "", text)


class TestFeed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_mod()

    def test_parse_feed(self):
        items = self.mod._parse_feed("IT之家", RSS_FIXTURE)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["title"], "第一条新闻")
        self.assertEqual(items[0]["link"], "https://www.ithome.com/1/1.htm")
        self.assertEqual(items[0]["source"], "IT之家")
        self.assertIn("11-18", items[0]["time"])
        self.assertGreater(items[0]["ts"], items[1]["ts"])

    def test_bad_feed(self):
        self.assertEqual(self.mod._parse_feed("x", b"not xml"), [])


class TestSearchParsing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_mod()

    def test_parse_bing(self):
        rows = self.mod._parse_bing(BING_FIXTURE)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["url"], "https://example.com/a")
        self.assertEqual(rows[0]["title"], "量子计算进展")      # 中文间空格被合并
        self.assertIn("摘要", rows[0]["snippet"])

    def test_clean_query(self):
        self.assertEqual(self.mod._clean_query("帮我查一下量子计算最新进展"), "量子计算最新进展")
        self.assertEqual(self.mod._clean_query("搜一下 北京 天气"), "北京 天气")

    def test_strip_entities(self):
        out = self.mod._strip("a&ensp;b&#0183;c")
        self.assertNotIn("&", out)          # 实体已反转义
        self.assertIn("·", out)
        # 中文被标签切出的空格会被合并
        self.assertEqual(self.mod._strip("<b>量子</b> <b>计算</b>"), "量子计算")

    def test_empty_query_returns_none(self):
        self.assertIsNone(self.mod._search_reply("查一下"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
