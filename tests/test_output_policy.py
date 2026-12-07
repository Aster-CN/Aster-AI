# -*- coding: utf-8 -*-
"""输出长度策略测试（2026-12-01）。

规则：陪伴 150 字；普通/Agent 15000 字；超模型上限改 3500 字。
"""
import unittest

import output_policy as op


class TestOutputPolicy(unittest.TestCase):
    def test_companion_cap(self):
        self.assertEqual(op.char_budget("companion"), 150)
        self.assertEqual(op.char_budget("陪伴"), 150)
        self.assertEqual(op.char_budget("emotional"), 150)

    def test_general_cap(self):
        self.assertEqual(op.char_budget("chat"), 15000)
        self.assertEqual(op.char_budget("agent"), 15000)
        self.assertEqual(op.char_budget(None), 15000)

    def test_fallback_when_model_too_small(self):
        # 模型单轮上限只有 4000 字：15000 超了 → 3500
        self.assertEqual(op.char_budget("chat", model_max_chars=4000), 3500)
        self.assertEqual(op.char_budget("agent", model_max_chars=4096), 3500)

    def test_tiny_model_respects_model_cap(self):
        # 模型上限比 3500 还低：取模型上限的一半，并切到 json 记忆 + 精炼日记
        self.assertEqual(op.char_budget("chat", model_max_chars=2000), 1000)
        self.assertEqual(op.memory_strategy("chat", model_max_chars=2000), "json+diary")
        self.assertEqual(op.memory_strategy("chat", model_max_chars=4000), "standard")
        self.assertEqual(op.memory_strategy("companion", model_max_chars=4000), "standard")

    def test_floor_of_tiny_model(self):
        self.assertGreaterEqual(op.char_budget("chat", model_max_chars=100), 64)

    def test_companion_unaffected_by_model_cap(self):
        self.assertEqual(op.char_budget("companion", model_max_chars=4000), 150)
        self.assertEqual(op.char_budget("companion", model_max_chars=100), 64)

    def test_token_budget_monotonic(self):
        self.assertLess(op.token_budget("companion"), op.token_budget("chat"))
        self.assertGreaterEqual(op.token_budget("companion"), 16)

    def test_truncate_keeps_whole_sentence(self):
        text = "第一句。" * 100  # 500 字
        out = op.truncate(text, "companion")
        self.assertLessEqual(len(out), 150)
        self.assertTrue(out.endswith("。"))

    def test_truncate_no_change_when_short(self):
        self.assertEqual(op.truncate("好。", "companion"), "好。")


if __name__ == "__main__":
    unittest.main()
