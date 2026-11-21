# -*- coding: utf-8 -*-
"""关键词裁剪与新闻链路的防带偏守卫。"""
import importlib.util
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import agent_gui as core  # noqa: E402

MOD = os.path.join(HERE, "mods", "net_read", "main.py")
spec = importlib.util.spec_from_file_location("net_read_guard", MOD)
net = importlib.util.module_from_spec(spec)
spec.loader.exec_module(net)


class FakeCtx(object):
    settings = {"search_results": 5}

    def __init__(self):
        self.query_hint = ""
        self.logs = []

    def log(self, tag, msg=""):
        self.logs.append((tag, msg))


class KeywordQueryTest(unittest.TestCase):
    def test_strips_address_words(self):
        self.assertEqual(core._keyword_query("Aster，今天天气怎么样"), "今天天气怎么样")
        self.assertEqual(core._keyword_query("星，帮我查一下 python 版本"), "python 版本")
        self.assertEqual(core._keyword_query("aster 的新闻"), "的新闻")

    def test_strips_kanYiKan_family(self):
        self.assertEqual(core._keyword_query("看一看今天的新闻吧"), "今天的新闻")
        self.assertEqual(core._keyword_query("听听今天的热点呀"), "今天的热点")

    def test_strips_tail_particles(self):
        self.assertEqual(core._keyword_query("今天天气怎么样呢"), "今天天气怎么样")


class NewsTopicTest(unittest.TestCase):
    def test_pure_chitchat_has_no_topic(self):
        self.assertEqual(net._news_topic("看一看今天的新闻吧"), "")
        self.assertEqual(net._news_topic("今天的新闻"), "")
        self.assertEqual(net._news_topic("Aster，看一看今天的新闻吧"), "")

    def test_real_topic_kept(self):
        self.assertEqual(net._news_topic("台风新闻"), "台风")
        self.assertEqual(net._news_topic("今天的科技新闻"), "科技")
        self.assertEqual(net._news_topic("Aster，台风新闻"), "台风")


class NewsNoFallbackTest(unittest.TestCase):
    def test_news_error_does_not_fall_back_to_generic_search(self):
        called = []

        def fake_search(ctx, q, limit=5):
            called.append(q)
            return [{"title": "今日头条", "url": "https://www.toutiao.com/", "snippet": ""}]

        with mock.patch.object(net, "_news_pipeline", return_value={"error": "没拿到当日条目"}), \
                mock.patch.object(net, "_search", side_effect=fake_search):
            res = net._search_pipeline(FakeCtx(), "Aster，看一看今天的新闻吧")
        self.assertIn("error", res)
        self.assertEqual(called, [])

    def test_news_context_is_returned_as_is(self):
        with mock.patch.object(net, "_news_pipeline",
                               return_value={"context": "【今日新闻】\n- 某条（2026-11-20）",
                                             "sources": ["https://www.chinanews.com.cn/"]}):
            res = net._search_pipeline(FakeCtx(), "今天有什么新闻")
        self.assertIn("【今日新闻】", res.get("context") or "")


class NewsRejectTest(unittest.TestCase):
    def test_non_news_domains_are_not_packed_as_news(self):
        junk = [{"title": "看字的意思", "url": "https://baike.baidu.com/item/看", "snippet": ""}]
        ctx = FakeCtx()
        with mock.patch.object(net, "_news_from_rss", return_value=([], [])), \
                mock.patch.object(net, "_search", return_value=junk):
            res = net._news_pipeline(ctx, "今天有什么新闻")
        self.assertIn("error", res)
        self.assertNotIn("【今日新闻】", res.get("context") or "")

    def test_news_domain_accepted(self):
        ok = [{"title": "台风“海葵”生成，中央气象台发布蓝色预警",
               "url": "https://www.chinanews.com.cn/gn/2026/11-20/10735002.shtml",
               "snippet": "2026-11-20"}]
        ctx = FakeCtx()
        with mock.patch.object(net, "_news_from_rss", return_value=([], [])), \
                mock.patch.object(net, "_search", return_value=ok):
            res = net._news_pipeline(ctx, "台风新闻")
        self.assertIn("【今日新闻】", res.get("context") or "")
        self.assertIn("chinanews.com.cn", res.get("context") or "")


if __name__ == "__main__":
    unittest.main()
