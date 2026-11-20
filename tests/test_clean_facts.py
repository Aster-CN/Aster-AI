# -*- coding: utf-8 -*-
"""云端事实清理工具的判定规则。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import clean_facts as cf  # noqa: E402


class JudgeTest(unittest.TestCase):
    def test_event_dropped(self):
        self.assertEqual(cf.judge("用户询问AI基于什么构建")[0], "drop")
        self.assertEqual(cf.judge("AI表示希望先获得感知Aster沉默的能力")[0], "drop")

    def test_inverted_dropped(self):
        self.assertEqual(cf.judge("用户的名字是Aster。")[1], "反向")
        self.assertEqual(cf.judge("Aster是AI的创造者")[1], "反向")
        self.assertEqual(cf.judge("AI的名字是「星」")[1], "反向")

    def test_canonical_kept(self):
        self.assertEqual(cf.judge("用户叫星，是Aster的创造者。")[0], "")
        self.assertEqual(cf.judge("Aster 只为星服务。")[0], "")


class PlanTest(unittest.TestCase):
    def test_duplicates_keep_first(self):
        rows = [(1, "AI称呼用户为「星」"), (2, "AI称呼用户为星"),
                (3, "用户叫星，是Aster的创造者。")]
        out = cf.plan(rows)
        self.assertEqual([(fid, action) for fid, _, action, _ in out], [(2, "drop")])

    def test_empty_and_punct_insensitive(self):
        rows = [(1, "用户的名字是 星。"), (2, "用户的名字是星")]
        out = cf.plan(rows)
        self.assertEqual([(fid, action) for fid, _, action, _ in out], [(2, "drop")])


if __name__ == "__main__":
    unittest.main()
