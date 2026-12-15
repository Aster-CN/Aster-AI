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


if __name__ == "__main__":
    unittest.main()
