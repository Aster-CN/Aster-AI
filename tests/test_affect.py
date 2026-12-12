# -*- coding: utf-8 -*-
import unittest

import affect


class AffectTests(unittest.TestCase):
    def test_reads_tired(self):
        m = affect.read_mood("今天好累，不想动")
        self.assertEqual(m.label, "疲惫")
        self.assertIn("累", m.cues)
        self.assertGreaterEqual(m.intensity, 2)

    def test_reads_low_and_angry(self):
        self.assertEqual(affect.read_mood("有点难过，想哭").label, "低落")
        self.assertEqual(affect.read_mood("烦死了").label, "烦躁")

    def test_plain_is_calm(self):
        self.assertEqual(affect.read_mood("今天外面风挺大的").label, "平静")

    def test_gap_hint_scales(self):
        self.assertEqual(affect.gap_hint(3, 0), "")
        self.assertIn("不翻旧账", affect.gap_hint(40, 0))
        self.assertIn("小时", affect.gap_hint(130, 0))

    def test_idle_cap_at_five(self):
        self.assertEqual(affect.idle_line(60, 0)[0], "speak")
        self.assertEqual(affect.idle_line(5, 0)[0], "wait")
        self.assertEqual(affect.idle_line(60, 4)[0], "speak")
        self.assertEqual(affect.idle_line(60, 5)[0], "stop")
        self.assertEqual(affect.MAX_PROACTIVE, 5)


if __name__ == "__main__":
    unittest.main()
