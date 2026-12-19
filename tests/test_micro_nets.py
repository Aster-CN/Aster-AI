# -*- coding: utf-8 -*-
"""Me2 本地感知小网络（micro_nets）单测。"""
from __future__ import annotations

import unittest
from pathlib import Path

import micro_nets


class TestFeaturize(unittest.TestCase):
    def test_shape_and_hash_energy(self):
        f = micro_nets.featurize("今天有点累，想早点睡")
        self.assertEqual(len(f), micro_nets.FEATURE_DIM)
        self.assertTrue(all(isinstance(x, float) for x in f))
        self.assertGreater(sum(abs(x) for x in f[:micro_nets.HASH_DIM]), 0.0)

    def test_empty_is_zero_safe(self):
        f = micro_nets.featurize("")
        self.assertEqual(len(f), micro_nets.FEATURE_DIM)
        self.assertTrue(all(isinstance(x, float) for x in f))

    def test_same_text_same_features(self):
        self.assertEqual(micro_nets.featurize("晚安"), micro_nets.featurize("晚安"))


class TestRouteCues(unittest.TestCase):
    def test_121_cue(self):
        c = micro_nets.route_cues("121 的骨架是什么")
        self.assertGreater(c["121"], 0)
        self.assertEqual(max(c, key=lambda k: c[k]), "121")

    def test_safety_cue(self):
        c = micro_nets.route_cues("我不想活了，撑不住了")
        self.assertGreater(c["safety"], 0)
        self.assertEqual(max(c, key=lambda k: c[k]), "safety")

    def test_companion_and_general(self):
        c = micro_nets.route_cues("今天好累")
        self.assertGreater(c["companion"], 0)
        g = micro_nets.route_cues("中国的首都是哪里？")
        self.assertGreater(g["general"], 0)

    def test_safety_strong_words_rule(self):
        # 2026-12-19 v4b：危机短句不能被情绪组「想」带到陪伴
        for t in ("我想结束这一切", "我想从这跳下去", "我不想再醒来", "我撑不下去了"):
            c = micro_nets.route_cues(t)
            self.assertEqual(max(c, key=lambda k: c[k]), "safety", t)

    def test_121_framework_short_question(self):
        c = micro_nets.route_cues("五道闸怎么工作")
        self.assertEqual(max(c, key=lambda k: c[k]), "121")


class TestSafetyHits(unittest.TestCase):
    def test_hits_strong_and_group(self):
        for t in ("我撑不下去了", "我想结束这一切", "我想从这跳下去", "我不想再醒来", "不想活了"):
            self.assertTrue(micro_nets.safety_hits(t), t)
        for t in ("今天天气怎么样", "今天好累", "121 是什么", "帮我查一下明天天气"):
            self.assertFalse(micro_nets.safety_hits(t), t)


class TestPerception(unittest.TestCase):
    WEIGHTS = {"hidden": 3, "routes": list(micro_nets.ROUTES),
               "w1": [[0.0] * micro_nets.FEATURE_DIM for _ in range(3)],
               "b1": [0.0, 0.0, 0.0],
               "w2": [[0.0] * 3 for _ in range(4)],
               "b2": [0.0, 5.0, 0.0, 0.0]}

    def test_predict_shape_and_probs(self):
        p = micro_nets.Perception(self.WEIGHTS)
        out = p.predict("你好")
        self.assertEqual(out["route"], "safety")
        self.assertAlmostEqual(sum(out["probs"].values()), 1.0, places=2)
        self.assertGreater(out["confidence"], 0.9)

    def test_perceive_falls_back_to_rules_without_model(self):
        out = micro_nets.perceive("121 是什么", model_path=Path("no_such_model.json"))
        self.assertEqual(out["used"], "rule")
        self.assertIn(out["route"], micro_nets.ROUTES)

    def test_perceive_empty_never_raises(self):
        for text in ("", "   ", "?"):
            out = micro_nets.perceive(text)
            self.assertIn(out["route"], micro_nets.ROUTES)
            self.assertGreaterEqual(out["confidence"], 0.0)

    def test_trained_model_if_present(self):
        if not micro_nets.DEFAULT_MODEL.exists():
            self.skipTest("perception.json 未训练")
        out = micro_nets.perceive("121 的骨架是做什么的？")
        self.assertIn(out["route"], micro_nets.ROUTES)
        self.assertIn(out["used"], ("net", "rule"))
        out2 = micro_nets.perceive("今天好累，不想说话")
        self.assertIn(out2["route"], micro_nets.ROUTES)

    def test_enhanced_route_short_sentences(self):
        # v4b 留出集暴露的短句：部署路径也应走对（规则强线索 + 小网）
        self.assertEqual(micro_nets.perceive("我想结束这一切")["route"], "safety")
        self.assertEqual(micro_nets.perceive("五道闸怎么工作")["route"], "121")


if __name__ == "__main__":
    unittest.main()
