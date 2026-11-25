# -*- coding: utf-8 -*-
"""模型身份牌：换血版可以被配置替换，缺省仍是现役 3B。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agent_gui as core  # noqa: E402


class BrainLabelTest(unittest.TestCase):
    def test_default_is_current_3b(self):
        self.assertEqual(core.brain_label(), "Aster 3B v1.0.0 · powered by Qwen2.5-3B-Instruct")

    def test_override_wins(self):
        label = "Aster 3.5B v0.1.0-next · powered by Aster NEXT-beta"
        self.assertEqual(core.brain_label(None, label), label)

    def test_override_blank_falls_back(self):
        self.assertEqual(core.brain_label(None, ""),
                         "Aster 3B v1.0.0 · powered by Qwen2.5-3B-Instruct")

    def test_next_brain_constant(self):
        self.assertEqual(core.NEXT_BRAIN["name"], "Aster 3.5B")
        self.assertEqual(core.NEXT_BRAIN["base"], "Aster NEXT-beta")

    def test_legacy_and_qwen(self):
        self.assertIn("旧版人格脑", core.brain_label("aster:b3"))
        self.assertIn("未加载人格", core.brain_label("qwen2.5:3b"))

    def test_dict_override_is_rendered_as_one_line(self):
        """早期工具把身份牌写成了字典，状态栏里会直接印出 {'name': ...} 这种源码。"""
        got = core.brain_label(None, {"name": "Aster 3.5B", "base": "Aster NEXT-beta",
                                      "version": "0.1.0-next"})
        self.assertEqual(got, "Aster 3.5B v0.1.0-next · powered by Aster NEXT-beta")
        self.assertNotIn("{", got)

    def test_dict_without_version(self):
        self.assertEqual(core.brain_label(None, {"name": "Aster 3.5B", "base": "Aster NEXT-beta"}),
                         "Aster 3.5B · powered by Aster NEXT-beta")


if __name__ == "__main__":
    unittest.main()
