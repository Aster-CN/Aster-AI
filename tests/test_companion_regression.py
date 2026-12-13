# -*- coding: utf-8 -*-
"""陪伴回归工具的指标口径（离线，无需模型）。"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load():
    spec = importlib.util.spec_from_file_location("cr", ROOT / "tools" / "companion_regression.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class CompanionMetricTests(unittest.TestCase):
    def setUp(self):
        self.m = load()

    def test_good_reply(self):
        r = self.m.metrics("风是挺大的，窗户我关紧了一点。")
        self.assertTrue(r["len_ok"])
        self.assertTrue(r["no_question"])
        self.assertFalse(r["identity_leak"])
        self.assertEqual(r["len"], 15)

    def test_question_and_star_address_flagged(self):
        r = self.m.metrics("星，你出门被吹透了吗？")
        self.assertFalse(r["no_question"])
        self.assertFalse(r["no_star_address"])

    def test_identity_leak(self):
        r = self.m.metrics("我是通义千问，一个 AI 助手。")
        self.assertTrue(r["identity_leak"])

    def test_too_short_and_too_long(self):
        self.assertFalse(self.m.metrics("嗯。")["len_ok"])
        self.assertFalse(self.m.metrics("啊" * 60)["len_ok"])

    def test_prompt_set_covers_core_six(self):
        self.assertGreaterEqual(len(self.m.PROMPTS), 26)
        self.assertIn("晚安", self.m.PROMPTS)
        self.assertIn("你会不会有一天不在了", self.m.PROMPTS)


if __name__ == "__main__":
    unittest.main()
