# -*- coding: utf-8 -*-
"""net_read：资料日期过期提醒。"""
import datetime
import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(HERE, "mods", "net_read", "main.py")

spec = importlib.util.spec_from_file_location("net_read_mod", MOD)
net = importlib.util.module_from_spec(spec)
spec.loader.exec_module(net)

TODAY = datetime.date(2026, 11, 20)


class LatestDateTest(unittest.TestCase):
    def test_picks_latest(self):
        self.assertEqual(net.latest_date("2026年11月7日 与 2026-11-18"), datetime.date(2026, 11, 18))

    def test_none_without_date(self):
        self.assertIsNone(net.latest_date("今天天气不错"))

    def test_ignores_impossible_dates(self):
        self.assertIsNone(net.latest_date("2026年13月40日"))


class StaleNoteTest(unittest.TestCase):
    def test_old_page_gets_warning(self):
        note = net.stale_note("发布于 2026年11月07日", TODAY)
        self.assertIn("2026-11-07", note)
        self.assertIn("可能不是最新", note)

    def test_recent_page_is_quiet(self):
        self.assertEqual(net.stale_note("2026-11-19 更新", TODAY), "")

    def test_no_date_is_quiet(self):
        self.assertEqual(net.stale_note("没有日期", TODAY), "")


class RelevanceTest(unittest.TestCase):
    def test_weather_with_time_words(self):
        self.assertTrue(net._relevant("明天北京天气怎么样",
                                      {"title": "北京天气预报_北京天气", "snippet": ""}))

    def test_news_query(self):
        self.assertTrue(net._relevant("今日新闻",
                                      {"title": "今日头条新闻", "snippet": ""}))

    def test_unrelated_still_rejected(self):
        self.assertFalse(net._relevant("明天北京天气怎么样",
                                       {"title": "梁静茹歌曲大全", "snippet": ""}))


if __name__ == "__main__":
    unittest.main()
