#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""陪伴模块单测。

临时目录用仓库内 `.testtmp/`（Windows 沙箱下 %TEMP% 可能不可写）。
"""
import json
import os
import shutil
import unittest
import uuid

from companion_module import (CompanionState, append_diary, load_diary,
                              recent_context, style_block)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTTMP = os.path.join(ROOT, ".testtmp")


def _tmpdir() -> str:
    path = os.path.join(TESTTMP, "companion-" + uuid.uuid4().hex[:8])
    os.makedirs(path, exist_ok=True)
    return path


class CompanionStateTests(unittest.TestCase):
    def test_defaults_and_clamp(self):
        st = CompanionState().clamp()
        self.assertEqual(st.affection, 0)
        self.assertEqual(st.stage(), "初识")
        st.affection, st.trust = 5000, -5
        st.clamp()
        self.assertEqual((st.affection, st.trust), (1000, 0))

    def test_stages(self):
        cases = [(0, "初识"), (29, "初识"), (30, "熟悉"), (69, "熟悉"),
                 (70, "亲近"), (89, "亲近"), (90, "依赖"), (1000, "依赖")]
        for value, label in cases:
            self.assertEqual(CompanionState(affection=value).stage(), label)

    def test_bump(self):
        st = CompanionState(affection=995, trust=99)
        st.bump(affection=10, trust=5)
        self.assertEqual((st.affection, st.trust), (1000, 100))

    def test_style_block_short_and_no_forbidden(self):
        block = style_block(CompanionState(affection=80, day=12), hour=22)
        self.assertLessEqual(len(block), 220)  # 2026-12-11 人格块扩为“同居女孩”，上限放宽
        for word in ("您", "Qwen", "通义", "模型"):
            self.assertNotIn(word, block)
        self.assertIn("晚上", block)
        self.assertIn("亲近", block)

    def test_style_time_words(self):
        for hour, word in ((6, "早上"), (12, "中午"), (15, "下午"),
                           (19, "晚上"), (2, "夜里")):
            self.assertIn(word, style_block(CompanionState(), hour=hour))


class DiaryTests(unittest.TestCase):
    def setUp(self):
        self.dir = _tmpdir()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_append_and_load(self):
        path = os.path.join(self.dir, "diary.json")
        st = CompanionState(affection=40)
        append_diary(path, "今天好累", "那先歇会儿。", st, date="2026-12-06")
        append_diary(path, "晚安", "睡吧，我在。", st, date="2026-12-06")
        rows = load_diary(path, limit=1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["reply"], "睡吧，我在。")
        ctx = recent_context(path)
        self.assertIn("晚安", ctx)
        self.assertIn("→", ctx)

    def test_keep_limit(self):
        path = os.path.join(self.dir, "diary.json")
        for i in range(8):
            append_diary(path, f"q{i}", f"a{i}", CompanionState(), keep=3)
        self.assertEqual(len(load_diary(path, limit=10)), 3)

    def test_missing_file_is_safe(self):
        self.assertEqual(load_diary(os.path.join(self.dir, "nope.json")), [])
        self.assertEqual(recent_context(os.path.join(self.dir, "nope.json")), "")

    def test_state_roundtrip(self):
        path = os.path.join(self.dir, "state.json")
        CompanionState(affection=120, trust=9, day=7, name="Aster").save(path)
        self.assertEqual(CompanionState.load(path).to_dict(),
                         CompanionState(affection=120, trust=9, day=7).to_dict())


if __name__ == "__main__":
    unittest.main()
