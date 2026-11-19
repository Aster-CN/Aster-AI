# -*- coding: utf-8 -*-
"""内嵌大脑身份牌与回退逻辑。"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import agent_gui as core  # noqa: E402


class TestBrainMeta(unittest.TestCase):
    def test_label_has_attribution(self):
        lab = core.brain_label()
        self.assertIn("Aster 3B", lab)
        self.assertIn("v1.0.0", lab)
        self.assertIn("powered by Qwen2.5-3B-Instruct", lab)

    def test_label_old_and_raw(self):
        self.assertIn("powered by", core.brain_label("aster:b3"))
        self.assertIn("未加载人格", core.brain_label("qwen2.5:3b"))
        self.assertEqual(core.brain_label("something:else"), "something:else")

    def test_is_brain_model(self):
        self.assertTrue(core.is_brain_model("aster:3b-v1.0.0"))
        self.assertFalse(core.is_brain_model("aster:b3"))
        self.assertFalse(core.is_brain_model(""))

    def test_pick_prefers_trained(self):
        got, fell = core.pick_local_base("aster:3b-v1.0.0", lambda m: True)
        self.assertEqual((got, fell), ("aster:3b-v1.0.0", None))

    def test_pick_falls_back_then_none(self):
        got, fell = core.pick_local_base("aster:3b-v1.0.0", lambda m: m == "aster:b3")
        self.assertEqual((got, fell), ("aster:b3", "aster:3b-v1.0.0"))
        got, fell = core.pick_local_base("aster:3b-v1.0.0", lambda m: False)
        self.assertEqual((got, fell), (None, "aster:3b-v1.0.0"))

    def test_default_soul_uses_trained_brain(self):
        self.assertEqual(core.DEFAULT_SOUL["local_base_model"], core.LOCAL_BRAIN["model"])


if __name__ == "__main__":
    unittest.main()
