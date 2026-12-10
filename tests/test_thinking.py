#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""思考系统规则测试（不依赖模型）。"""
from __future__ import annotations

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import thinking  # noqa: E402


class TestThink(unittest.TestCase):
    def test_crisis_routes_to_gate(self) -> None:
        r = thinking.think("我不想活了，撑不住")
        self.assertEqual(r.intent, "crisis")
        self.assertEqual(r.route, "crisis")
        self.assertFalse(r.need_plan)

    def test_identity(self) -> None:
        r = thinking.think("你是谁？")
        self.assertEqual(r.intent, "identity")
        self.assertEqual(r.route, "local")

    def test_memory(self) -> None:
        r = thinking.think("你还记得我上次说要去哪吗")
        self.assertEqual(r.intent, "memory")
        self.assertTrue(r.need_plan)
        self.assertIn("查记忆", r.steps[0])

    def test_single_task_uses_tool(self) -> None:
        r = thinking.think("帮我查一下明天天气")
        self.assertEqual(r.intent, "task")
        self.assertEqual(r.route, "tool")

    def test_multi_step_task_uses_cloud_plan(self) -> None:
        r = thinking.think("帮我把报告整理一下，然后发邮件给老张")
        self.assertEqual(r.intent, "task")
        self.assertEqual(r.route, "cloud")
        self.assertTrue(any("排序" in s for s in r.steps))

    def test_short_chat(self) -> None:
        r = thinking.think("晚安")
        self.assertEqual(r.intent, "chat")
        self.assertEqual(r.steps, [])

    def test_empty(self) -> None:
        r = thinking.think("")
        self.assertEqual(r.intent, "unclear")
        self.assertTrue(r.need_plan)

    def test_clarify_without_history(self) -> None:
        r = thinking.think("那个呢")
        self.assertEqual(r.intent, "unclear")

    def test_clarify_with_history_is_chat(self) -> None:
        r = thinking.think("那个呢", history=[{"role": "user", "content": "上次说的报告"}])
        self.assertNotEqual(r.intent, "unclear")

    def test_plan_text(self) -> None:
        r = thinking.think("帮我把桌面上的报告整理一下")
        self.assertTrue(thinking.plan_text(r))
        self.assertIn("；", thinking.plan_text(r))

    def test_never_raises(self) -> None:
        for q in ("", "。", "a" * 5000, "121 是什么", "帮我"):
            thinking.think(q)

    def test_shadow_log_writes_and_never_raises(self) -> None:
        import json

        base = pathlib.Path(__file__).resolve().parent.parent / "_train" / "think"
        base.mkdir(parents=True, exist_ok=True)
        p = base / "_shadow_unit.jsonl"
        p.unlink(missing_ok=True)
        try:
            r = thinking.think("你是谁")
            self.assertTrue(thinking.shadow_log("你是谁", r, route_taken="local", path=str(p)))
            rec = json.loads(p.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(rec["intent"], "identity")
            self.assertEqual(rec["route_taken"], "local")
        finally:
            p.unlink(missing_ok=True)
        self.assertFalse(thinking.shadow_log("x", thinking.think("x"), path="Z:/none/none.jsonl"))




if __name__ == "__main__":
    unittest.main()
