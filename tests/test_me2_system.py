# -*- coding: utf-8 -*-
"""Me2 本地智慧神经网络系统 · 编排层（me2_system）单测。"""
from __future__ import annotations

import unittest

import me2_system


class TestPrepare(unittest.TestCase):
    def test_crisis_gate_direct(self):
        p = me2_system.prepare("我不想活了")
        self.assertEqual(p["route"], "crisis")
        self.assertTrue(p["direct"])
        self.assertEqual(p["system"], "")
        self.assertIn("crisis_gate", p["used"])

    def test_framework_direct_121(self):
        p = me2_system.prepare("121 的骨架是什么？")
        self.assertEqual(p["route"], "framework")
        self.assertIn("骨架", p["direct"])
        self.assertTrue(any(t.startswith("直答") for t in p["trace"]))

    def test_identity_creator_in_system(self):
        p = me2_system.prepare("谁创造你的？")
        self.assertIn("Aster-ded", p["system"])
        self.assertIn("创造者", p["system"])

    def test_general_without_companion(self):
        p = me2_system.prepare("太阳为什么是圆的")
        self.assertEqual(p["route"], "general")
        self.assertIsNone(p["direct"])
        self.assertTrue(p["system"])
        self.assertNotIn("陪伴模式", p["system"])

    def test_companion_promotion(self):
        p = me2_system.prepare("今天好累", {"companion": True})
        self.assertEqual(p["route"], "companion")
        self.assertTrue(p["system"])
        self.assertIn("陪伴模式", p["system"])
        self.assertTrue(any(t.startswith("路由提升") for t in p["trace"]))
        self.assertIn("micro_nets", p["used"])
        self.assertIn("me2_state", p["used"])
        self.assertIsNotNone(p["thought"])

    def test_companion_mode_styles_factual_question(self):
        p = me2_system.prepare("今天天气怎么样", {"companion": True})
        self.assertEqual(p["route"], "general")
        self.assertTrue(p["system"])
        self.assertIn("陪伴模式", p["system"])
        self.assertIsNone(p["thought"])

    def test_agent_route(self):
        p = me2_system.prepare("帮我查一下明天天气")
        self.assertEqual(p["route"], "agent")
        self.assertTrue(p["system"])

    def test_memory_route_injects_hits(self):
        p = me2_system.prepare("你还记得我上次说的吗",
                               {"memory_fn": lambda q: [("名字", "小星")]})
        self.assertEqual(p["route"], "memory")
        self.assertIn("小星", p["system"])

    def test_never_raises_on_empty(self):
        for ctx in (None, {}, {"companion": True}, {"use_net": False}):
            p = me2_system.prepare("", ctx)
            self.assertIn(p["route"], {"crisis", "safety", "framework", "memory",
                                       "agent", "companion", "general"})

    def test_describe_one_line(self):
        p = me2_system.prepare("今天好累", {"companion": True})
        line = me2_system.describe(p)
        self.assertIn("route=companion", line)
        self.assertIn("trace=", line)


if __name__ == "__main__":
    unittest.main()
