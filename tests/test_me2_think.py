# -*- coding: utf-8 -*-
"""Me2 思考节点（me2_think.py）单测：不调模型，用假 call。"""
import json
import unittest

from me2_think import compose_system, should_think, think, to_json

BASE = "你是 Aster，说话一到三句。"


class ShouldThinkTest(unittest.TestCase):
    def test_plain_chat(self):
        self.assertTrue(should_think("今天好累。"))

    def test_short_or_greeting(self):
        for q in ("", "嗯", "晚安", "谢谢"):
            self.assertFalse(should_think(q), q)

    def test_crisis_and_direct(self):
        self.assertFalse(should_think("我不想活了", {"crisis": True}))
        self.assertFalse(should_think("121 是什么？", {"direct_answer": True}))

    def test_perception_gate_skips_factual_and_framework(self):
        # 感知层合并：事实题 / 121 框架题不空想；陪伴题仍想
        for q in ("太阳为什么是圆的", "怎么煮鸡蛋", "121 的骨架是什么"):
            self.assertFalse(should_think(q), q)
        self.assertTrue(should_think("有点难过"))
        self.assertTrue(should_think("今天好累，不想说话"))

    def test_ctx_route_overrides_perception(self):
        self.assertFalse(should_think("今天好累。", {"route": "general"}))
        self.assertTrue(should_think("太阳为什么是圆的", {"route": "companion"}))


class ThinkTest(unittest.TestCase):
    def test_skip_returns_rule(self):
        r = think(lambda *a: "不该调用", "嗯")
        self.assertEqual(r["source"], "skip")

    def test_model_thought_parsed(self):
        raw = "需要：先接住\n情绪：累\n分寸：安静\n意思：别硬撑"
        r = think(lambda *a: raw, "今天好累。")
        self.assertEqual(r["source"], "model")
        self.assertEqual(r["need"], "先接住")
        self.assertEqual(r["brief"], "别硬撑")

    def test_bad_output_kept_as_free_thought(self):
        r = think(lambda *a: "我不太会写这个", "今天好累。")
        self.assertEqual(r["source"], "model_free")
        self.assertTrue(r["brief"])

    def test_call_error_falls_back(self):
        def boom(*a):
            raise RuntimeError("offline")
        r = think(boom, "今天好累。")
        self.assertEqual(r["source"], "rule")


class ComposeTest(unittest.TestCase):
    def test_skip_keeps_base(self):
        self.assertEqual(compose_system(BASE, {"source": "skip"}), BASE)

    def test_block_added_without_leak(self):
        th = {"need": "接住", "affect": "累", "stance": "安静", "brief": "别硬撑", "source": "model"}
        s = compose_system(BASE, th)
        self.assertIn("你刚在心里想的是", s)
        self.assertIn("别硬撑", s)
        self.assertNotIn("腹稿：", s)

    def test_to_json_valid(self):
        self.assertEqual(json.loads(to_json({"a": 1})), {"a": 1})


if __name__ == "__main__":
    unittest.main()
