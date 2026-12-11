# -*- coding: utf-8 -*-
"""121Pro 输出策略层测试。"""
from __future__ import annotations

import unittest

from output_policy import finalize, is_question, sentences


class OutputPolicyTest(unittest.TestCase):
    def test_sentences_split_on_end_punct(self) -> None:
        self.assertEqual(sentences("风大。我走回来的！你呢？"), ["风大。", "我走回来的！", "你呢？"])

    def test_is_question_detects_tail(self) -> None:
        for s in ("你还好吗？", "你在想什么？", "今天冷吗", "你饿了呢"):
            self.assertTrue(is_question(s), s)
        for s in ("我在。", "风大，走路小心点。", "别急着开门。"):
            self.assertFalse(is_question(s), s)

    def test_keeps_single_trailing_question(self) -> None:
        self.assertEqual(finalize("风大，我走回来的。你那边呢？"), "风大，我走回来的。你那边呢？")

    def test_drops_extra_questions_beyond_one(self) -> None:
        out = finalize("你回来了？吃饭了吗？今天冷吗？")
        self.assertEqual(out, "你回来了？")

    def test_caps_three_sentences(self) -> None:
        out = finalize("我今天加班。回来路上风很大。饭还没吃。灯还亮着。")
        self.assertEqual(out, "我今天加班。回来路上风很大。饭还没吃。")

    def test_keep_first_when_all_questions(self) -> None:
        self.assertEqual(finalize("你在吗？"), "你在吗？")

    def test_drop_all_questions_legacy(self) -> None:
        self.assertEqual(finalize("风大。你还好吗？", drop_questions=True), "风大。")

    def test_empty_input(self) -> None:
        self.assertEqual(finalize(""), "")
        self.assertEqual(finalize("   "), "")


if __name__ == "__main__":
    unittest.main()
