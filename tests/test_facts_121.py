#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""121 检索（facts_121）单测。"""
import unittest

from facts_121 import answer_hint, format_block, retrieve


class Facts121Tests(unittest.TestCase):
    def test_four_parts(self):
        hits = retrieve("121 的四个部件是什么")
        titles = [t for t, _ in hits]
        self.assertTrue(("四件" in titles) or ("定义" in titles))

    def test_memory_rule(self):
        hits = retrieve("记忆为什么不能删")
        blob = format_block(hits)
        self.assertIn("只增不删", blob)

    def test_identity(self):
        hits = retrieve("你是谁，谁创造的")
        blob = format_block(hits)
        self.assertIn("Aster", blob)

    def test_no_hit_returns_empty(self):
        self.assertEqual(answer_hint("今天北京天气怎么样"), "")

    def test_block_has_header_and_limit(self):
        hits = retrieve("121 是什么")
        block = format_block(hits, limit=80)
        self.assertTrue(block.startswith("【本地记忆】"))
        self.assertLessEqual(len(block), 80 + 20)

    def test_top_k(self):
        hits = retrieve("121 的骨架、灵魂、记忆、四肢分别是什么", top_k=1)
        self.assertEqual(len(hits), 1)


if __name__ == "__main__":
    unittest.main()
