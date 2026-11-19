# -*- coding: utf-8 -*-
"""上下文预算：常量与裁剪/截断行为（不启动引擎）。"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import agent_gui as core  # noqa: E402


class TestContextBudget(unittest.TestCase):
    def test_constants_match_measurement(self):
        # 实测 1 汉字≈1 token；8192 可容 8154 字，裁剪线必须低于它且高于 4096 上限
        self.assertEqual(core.EMBED_CTX, 8192)
        self.assertGreater(core.EMBED_PROMPT_CHARS, 4041)
        self.assertLess(core.EMBED_PROMPT_CHARS, 8154)

    def test_single_huge_message_is_truncated(self):
        msgs = [{"role": "user", "content": "啊" * 9000}]
        out = core._shrink_messages(msgs, 2000)
        self.assertLessEqual(len(out[0]["content"]), 2001)  # 截断加了一个省略号
        self.assertTrue(out[0]["content"].startswith("…"))

    def test_system_and_tail_kept(self):
        msgs = [{"role": "system", "content": "规则"},
                {"role": "user", "content": "早"},
                {"role": "assistant", "content": "a" * 5000},
                {"role": "user", "content": "现在呢"}]
        out = core._shrink_messages(msgs, 3000)
        self.assertEqual(out[0]["content"], "规则")
        self.assertEqual(out[-1]["content"], "现在呢")
        self.assertLessEqual(sum(len(m["content"]) for m in out), 3000)

    def test_noop_when_within_budget(self):
        msgs = [{"role": "user", "content": "在吗"}]
        self.assertEqual(core._shrink_messages(msgs, 100), msgs)


if __name__ == "__main__":
    unittest.main()
