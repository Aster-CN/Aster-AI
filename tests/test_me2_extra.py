# -*- coding: utf-8 -*-
"""Me2 V2：状态层与路由精度（防闲聊劫持）。"""
import os
import unittest

import me2_router
import me2_state


class Me2StateTest(unittest.TestCase):
    def test_stage_thresholds(self):
        self.assertEqual(me2_state.stage_for(1), "初识")
        self.assertEqual(me2_state.stage_for(10), "初识")
        self.assertEqual(me2_state.stage_for(11), "熟悉")
        self.assertEqual(me2_state.stage_for(60), "熟悉")
        self.assertEqual(me2_state.stage_for(61), "亲近")
        self.assertEqual(me2_state.stage_for(200), "亲近")
        self.assertEqual(me2_state.stage_for(201), "依赖")

    def test_affinity_clamped(self):
        self.assertEqual(me2_state.clamp_affinity(-5), 0)
        self.assertEqual(me2_state.clamp_affinity(120), 100)
        self.assertEqual(me2_state.clamp_affinity("x"), 0)

    def test_touch_same_day_keeps_day(self):
        s = me2_state.initial("2026-12-13")
        s = me2_state.touch(s, "2026-12-13", hint="下雨")
        self.assertEqual(s["day"], 1)
        self.assertEqual(s["last_hint"], "下雨")
        self.assertGreaterEqual(s["affinity"], 0)

    def test_touch_cross_day_increments_once(self):
        s = me2_state.initial("2026-12-13")
        s = me2_state.touch(s, "2026-12-14")
        s = me2_state.touch(s, "2026-12-14")
        self.assertEqual(s["day"], 2)
        self.assertEqual(s["last_date"], "2026-12-14")

    def test_affinity_caps_at_100(self):
        s = me2_state.initial("2026-12-13")
        s["affinity"] = 99
        s = me2_state.touch(s, "2026-12-13", delta=5)
        self.assertEqual(s["affinity"], 100)

    def test_badge(self):
        s = {"day": 6, "affinity": 3, "last_hint": "", "mood": "", "last_date": "2026-12-13"}
        self.assertEqual(me2_state.badge(s), "💗 陪伴中 · 第6天 · 初识")

    def test_save_load_roundtrip(self):
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".testtmp", "me2state")
        os.makedirs(root, exist_ok=True)
        path = os.path.join(root, "state.json")
        s = me2_state.touch(me2_state.initial("2026-12-13"), "2026-12-14", hint="风大")
        me2_state.save(path, s)
        got = me2_state.load(path)
        self.assertEqual(got["day"], 2)
        self.assertEqual(got["last_hint"], "风大")

    def test_load_missing_returns_initial(self):
        got = me2_state.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "no-such-file.json"))
        self.assertEqual(got["day"], 1)
        self.assertEqual(got["affinity"], 0)


class Me2RouterPrecisionTest(unittest.TestCase):
    def test_memory_word_in_chat_not_hijacked(self):
        self.assertEqual(me2_router.route("我记忆力不太好")["route"], "general")
        self.assertEqual(me2_router.route("我记性差，老忘事")["route"], "general")

    def test_memory_question_still_framework(self):
        out = me2_router.route("记忆会删吗")
        self.assertEqual(out["route"], "framework")

    def test_identity_never_framework(self):
        for q in ("你是谁", "你叫什么", "谁创造你的"):
            self.assertIsNone(me2_router.framework_answer(q))

    def test_mod_question(self):
        out = me2_router.route("MOD 要联网吗")
        self.assertEqual(out["route"], "framework")


if __name__ == "__main__":
    unittest.main()
