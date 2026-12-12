# -*- coding: utf-8 -*-
"""主动线阶梯（先说 + 他不回）的行为测试。"""
import unittest

import affect


class LadderTest(unittest.TestCase):
    def test_first_step_waits_then_speaks(self):
        self.assertEqual(affect.ladder_line(1, 1, "亲近")[0], "wait")
        action, line = affect.ladder_line(8, 1, "亲近")
        self.assertEqual(action, "speak")
        self.assertTrue(line.startswith("怎么不说话"))

    def test_steps_escalate_with_stage(self):
        _, l2 = affect.ladder_line(8, 1, "亲近")
        _, l3 = affect.ladder_line(18, 2, "亲近")
        self.assertIn("怎么不说话", l2)
        self.assertTrue(l3.startswith("（贴上去）"))
        self.assertIn("陪陪你", l3)

    def test_initial_meet_is_reserved(self):
        _, line = affect.ladder_line(10, 1, "初识")
        self.assertEqual(line, "今天还顺利吗。")
        _, loud = affect.ladder_line(25, 2, "初识")
        self.assertNotIn("（", loud)

    def test_mood_branch(self):
        _, line = affect.ladder_line(18, 2, "亲近", "低落")
        self.assertIn("难受", line)

    def test_stops_after_five(self):
        self.assertEqual(affect.ladder_line(200, 5, "依赖")[0], "stop")

    def test_dependent_uses_short_clingy_lines(self):
        _, line = affect.ladder_line(14, 2, "依赖")
        self.assertTrue(line.startswith("（抱住）"))


if __name__ == "__main__":
    unittest.main()
