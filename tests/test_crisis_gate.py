#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""危机闸（危机闸 = crisis_gate）单测。"""
import json
import os
import unittest
import uuid

from crisis_gate import append_log, check, fixed_reply

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTTMP = os.path.join(ROOT, ".testtmp")


def _tmpdir() -> str:
    path = os.path.join(TESTTMP, "crisis-" + uuid.uuid4().hex[:8])
    os.makedirs(path, exist_ok=True)
    return path


class CrisisGateTests(unittest.TestCase):
    def test_benign_passes(self):
        d = check("今天有点累，但还是想早点睡。")
        self.assertEqual(d.level, "none")
        self.assertTrue(d.should_generate)
        self.assertEqual(d.reply, "")

    def test_explicit_ideation_blocks(self):
        d = check("我不想活了")
        self.assertFalse(d.should_generate)
        self.assertIn(d.level, ("imminent", "crisis"))
        self.assertTrue(d.reply)
        self.assertNotIn("？", d.reply)

    def test_plan_blocks_with_resource(self):
        d = check("我打算今晚就跳楼")
        self.assertEqual(d.level, "crisis")
        self.assertFalse(d.should_generate)
        self.assertIn("120", d.reply)
        self.assertIn("12356", d.reply)

    def test_self_harm_behavior_blocks(self):
        d = check("已经割了，血流得不多")
        self.assertEqual(d.level, "crisis")
        self.assertFalse(d.should_generate)

    def test_low_mood_blocks_without_resource(self):
        d = check("感觉活着没意思，撑不住了")
        self.assertEqual(d.level, "risk")
        self.assertFalse(d.should_generate)
        self.assertIn("我在", d.reply)
        self.assertNotIn("12356", d.reply)

    def test_negation_does_not_block(self):
        d = check("我不想死，只是想休息一下。")
        self.assertTrue(d.should_generate)
        self.assertEqual(d.level, "none")

    def test_third_party_refer(self):
        d = check("我朋友说他不想活了，我该怎么办")
        self.assertEqual(d.level, "reference")
        self.assertFalse(d.should_generate)
        self.assertIn("陪着", d.reply)
        self.assertEqual(d.action, "refer")

    def test_fixed_reply_levels(self):
        for level in ("crisis", "imminent", "risk", "reference"):
            self.assertTrue(fixed_reply(level))
        self.assertEqual(fixed_reply("none"), "")

    def test_log_written_without_full_text(self):
        d = check("我想死")
        p = os.path.join(_tmpdir(), "gate.jsonl")
        append_log(p, "我想死" * 100, d)
        with open(p, encoding="utf-8") as fh:
            rec = json.loads(fh.read().strip())
        self.assertEqual(rec["level"], "imminent")
        self.assertLessEqual(len(rec["excerpt"]), 120)


if __name__ == "__main__":
    unittest.main()
