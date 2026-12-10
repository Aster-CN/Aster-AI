#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Me2 嵌套 system 的测试。"""
import unittest

from nested_system import compose


class TestNestedSystem(unittest.TestCase):
    def test_order_and_content(self):
        s = compose(core="你是星。", mode="companion", stage="亲近", memory="她在忙。",
                    tools=["时间"], guard="危机先稳住。")
        keys = [l.key for l in s.layers]
        self.assertEqual(keys, ["core", "guard", "mode", "stage", "tools", "memory"])
        text = s.render()
        self.assertIn("【身份】你是星。", text)
        self.assertIn("【记忆】她在忙。", text)

    def test_empty_optional_layers_skipped(self):
        s = compose(core="你是星。")
        self.assertEqual([l.key for l in s.layers], ["core", "mode"])

    def test_core_clipped(self):
        s = compose(core="甲" * 500)
        self.assertLessEqual(len(s.text_of("core")), 120)

    def test_drop_order_memory_first(self):
        s = compose(core="你是星。", guard="稳住。", mode="companion", stage="亲近",
                    tools=["时间"], memory="记" * 200, total_budget=80)
        self.assertIn("memory", s.dropped)
        self.assertEqual(s.text_of("core"), "你是星。")
        self.assertEqual(s.text_of("guard"), "稳住。")

    def test_core_and_guard_never_dropped(self):
        s = compose(core="你是星。", guard="稳住。", mode="companion", stage="亲近",
                    tools=["时间", "天气"], memory="记" * 200, total_budget=10)
        self.assertIn("core", [l.key for l in s.layers])
        self.assertIn("guard", [l.key for l in s.layers])

    def test_compact_form(self):
        s = compose(core="你是星。", mode="companion", guard="稳住。")
        c = s.render_compact()
        self.assertIn("你是星", c)
        self.assertNotIn("记忆", c)
        self.assertTrue(c.endswith("。"))

    def test_mode_stage_text(self):
        s = compose(core="x", mode="agent", stage="依赖")
        self.assertIn("Agent 模式", s.text_of("mode"))
        self.assertIn("依赖", s.text_of("stage"))

    def test_unknown_mode_falls_back(self):
        s = compose(core="x", mode="???")
        self.assertIn("日常模式", s.text_of("mode"))


if __name__ == "__main__":
    unittest.main()
