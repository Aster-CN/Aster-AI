# -*- coding: utf-8 -*-
"""本地引擎回复清洗：不让模型复读对话记录。"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import agent_gui as core  # noqa: E402


class TestCleanReply(unittest.TestCase):
    def test_cuts_next_speaker(self):
        raw = "你累就歇会儿。\n用户: 我还有事要问你"
        self.assertEqual(core._clean_reply(raw), "你累就歇会儿。")

    def test_cuts_ai_marker(self):
        self.assertEqual(core._clean_reply("嗯。\nAI: 嗯。"), "嗯。")

    def test_cuts_echoed_prompt_head(self):
        prompt = "记忆:你将为所有“星”服务\n用户: 我今天有点累"
        raw = "记忆:你将为所有“星”服务\n用户: 我今天有点累\n星：累就歇着。"
        self.assertEqual(core._clean_reply(raw, prompt), "")

    def test_plain_reply_untouched(self):
        self.assertEqual(core._clean_reply(" 在呢。 "), "在呢。")

    def test_marker_at_start_kept(self):
        # 回复本身以「用户」开头（少见的正常情况）不应该被清成空
        self.assertEqual(core._clean_reply("用户说得对。"), "用户说得对。")

    def test_stop_sequences_present(self):
        self.assertIn("\n用户:", core.EMBED_STOPS)
        self.assertIn("\nAI:", core.EMBED_STOPS)


if __name__ == "__main__":
    unittest.main()
