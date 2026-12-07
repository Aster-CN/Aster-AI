#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""危机闸 / 121 检索在 agent_gui 里的接线测试（不建窗口）。"""
import os
import unittest
from unittest import mock

import agent_gui as gui

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _app(soul):
    app = object.__new__(gui.AI_Agent)
    app.soul = soul
    return app


class CrisisWiringTests(unittest.TestCase):
    def test_blocks_ideation_with_fixed_reply(self):
        app = _app({"guard": {"crisis": True}})
        with mock.patch.object(gui, "_logs_dir", return_value=os.path.join(ROOT, ".testtmp")):
            reply, d = app._crisis_check("用户: 我不想活了")
        self.assertIsNotNone(reply)
        self.assertFalse(d.should_generate)
        self.assertEqual(reply, gui._crisis_gate.fixed_reply(d.level))

    def test_benign_passes(self):
        app = _app({"guard": {"crisis": True}})
        reply, d = app._crisis_check("用户: 今天有点累")
        self.assertIsNone(reply)
        self.assertTrue(d.should_generate)

    def test_switch_off(self):
        app = _app({"guard": {"crisis": False}})
        reply, d = app._crisis_check("用户: 我想死")
        self.assertIsNone(reply)
        self.assertIsNone(d)

    def test_missing_module_does_not_break(self):
        app = _app({"guard": {"crisis": True}})
        with mock.patch.object(gui, "_crisis_gate", None):
            self.assertEqual(app._crisis_check("用户: 我想死"), (None, None))


class Facts121WiringTests(unittest.TestCase):
    def test_off_returns_system_unchanged(self):
        app = _app({"guard": {"facts_121": False}})
        self.assertEqual(app._with_facts121("121 是什么", "SYS"), "SYS")

    def test_on_appends_block(self):
        app = _app({"guard": {"facts_121": True}})
        out = app._with_facts121("121 的四个部件是什么", "SYS")
        self.assertTrue(out.startswith("SYS"))
        self.assertIn("【本地记忆】", out)

    def test_on_miss_keeps_system(self):
        app = _app({"guard": {"facts_121": True}})
        self.assertEqual(app._with_facts121("今晚吃什么", "SYS"), "SYS")


if __name__ == "__main__":
    unittest.main()
