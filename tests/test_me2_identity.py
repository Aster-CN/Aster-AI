#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""me2_identity 单元测试。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from me2_identity import (  # noqa: E402
    CONSTITUTION_SUMMARY, IDENTITY_CORE, assemble_system, correction_hint, self_check,
)


class IdentityTest(unittest.TestCase):
    def test_layer_order(self) -> None:
        s = assemble_system(stage="熟悉", cards="问：121 是什么\n答：骨架", web="网页内容")
        self.assertLess(s.index("【宪法】"), s.index("你是 Aster"))
        self.assertLess(s.index("你是 Aster"), s.index("问：121"))

    def test_budget_keeps_constitution_and_identity(self) -> None:
        s = assemble_system(stage="熟悉" * 50, cards="卡" * 200, web="网" * 200,
                            memory="记" * 100, tools="工" * 100, budget=300)
        self.assertIn("【宪法】", s)
        self.assertIn("你是 Aster", s)
        self.assertLessEqual(len(s), 300)

    def test_trim_order_drops_web_first(self) -> None:
        s = assemble_system(cards="卡片内容" * 10, web="网页内容" * 30, budget=200)
        self.assertNotIn("网页内容", s)
        self.assertIn("卡片内容", s)

    def test_self_check_flags_qwen(self) -> None:
        self.assertTrue(self_check("我是Qwen，由阿里云开发"))
        self.assertEqual(self_check("我是 Aster，121 是我的骨架"), [])

    def test_self_check_ok_for_normal(self) -> None:
        self.assertEqual(self_check("今天有点累，我在。"), [])

    def test_correction_hint(self) -> None:
        self.assertEqual(correction_hint([]), "")
        hint = correction_hint(["自称了他家模型：qwen"])
        self.assertIn("Aster", hint)

    def test_core_lengths(self) -> None:
        self.assertLessEqual(len(CONSTITUTION_SUMMARY), 120)
        self.assertLessEqual(len(IDENTITY_CORE), 90)


if __name__ == "__main__":
    unittest.main()
