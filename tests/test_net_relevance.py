# -*- coding: utf-8 -*-
"""查询词清洗 + 结果相关性门槛（拦掉字典页充数）。"""
import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = importlib.util.spec_from_file_location(
    "net_read_mod", os.path.join(HERE, "mods", "net_read", "main.py"))
nr = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(nr)


class TestCleanQuery(unittest.TestCase):
    def test_news_via_site_word_collapses_to_topic(self):
        # 事故原样：「那就试一试，看看新闻网今天的新闻」曾查成「那就试一试 网 的 最新消息」
        self.assertEqual(nr._clean_query("那就试一试，看看新闻网今天的新闻"), "今天的新闻")

    def test_news_without_time_gets_today(self):
        self.assertEqual(nr._clean_query("看新闻"), "今日新闻")

    def test_weather_keeps_time_word(self):
        self.assertEqual(nr._clean_query("帮我查一下明天天气"), "明天天气")

    def test_chitchat_not_mangled(self):
        self.assertEqual(nr._clean_query("今天好累"), "今天好累")


class TestRelevance(unittest.TestCase):
    def test_dictionary_page_rejected(self):
        bad = {"title": "那（汉语汉字）_百度百科", "snippet": "那，形声字，本从冉声", "url": "u"}
        self.assertFalse(nr._relevant("今天新闻", bad))

    def test_news_page_accepted(self):
        good = {"title": "今日要闻：多地出台新政策", "snippet": "今天新闻速览", "url": "u"}
        self.assertTrue(nr._relevant("今天新闻", good))

    def test_empty_query_accepts_all(self):
        self.assertTrue(nr._relevant("", {"title": "x", "snippet": "y"}))


if __name__ == "__main__":
    unittest.main()
