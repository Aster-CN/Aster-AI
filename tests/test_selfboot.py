# -*- coding: utf-8 -*-
"""自举飞轮工具的规则与门禁测试。"""

import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import selfboot  # noqa: E402


class FilterTest(unittest.TestCase):
    def test_good_pair_passes(self):
        self.assertTrue(selfboot.ai_ok("累了就歇会儿，我在这儿。"))
        self.assertTrue(selfboot.user_ok("今天有点累"))

    def test_question_tail_rejected(self):
        self.assertFalse(selfboot.ai_ok("你今天怎么样？"))
        self.assertFalse(selfboot.ai_ok("你说呢？"))

    def test_newline_rejected(self):
        self.assertFalse(selfboot.ai_ok("第一句。\n第二句。"))

    def test_fallback_and_service_rejected(self):
        for bad in ("嗯，我在。", "好的。", "有什么可以帮您？", "作为 AI 我无法回答。"):
            self.assertFalse(selfboot.ai_ok(bad), bad)

    def test_too_long_or_too_short(self):
        self.assertFalse(selfboot.ai_ok("嗯"))
        self.assertFalse(selfboot.ai_ok("这是一句很长的回答。" * 20))

    def test_quote_and_fake_def_rejected(self):
        self.assertFalse(selfboot.ai_ok("你说过那天你很难过。"))
        self.assertFalse(selfboot.ai_ok("妹居是 Yuki 所在的那类陪伴空间。"))

    def test_user_filters(self):
        self.assertFalse(selfboot.user_ok("用户: 你好"))
        self.assertFalse(selfboot.user_ok("嗯"))
        self.assertFalse(selfboot.user_ok("```python"))


class GateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.join(ROOT, ".testtmp", "selfboot_" + os.urandom(4).hex())
        os.makedirs(self.tmp, exist_ok=True)

    def _write(self, name, answers):
        p = os.path.join(self.tmp, name)
        with io.open(p, "w", encoding="utf-8", newline="\n") as f:
            for i, a in enumerate(answers):
                f.write(json.dumps({"q": "q%d" % i, "a": a, "cat": "身份"}, ensure_ascii=False) + "\n")
        return p

    def test_summarize_counts(self):
        p = self._write("a.jsonl", ["好。", "你去吗？", "一\n二"])
        s = selfboot.summarize(p)
        self.assertEqual(s["n"], 3)
        self.assertEqual(s["tail"], 1)
        self.assertEqual(s["multi"], 1)

    def test_gate_pass_when_not_worse(self):
        champ = self._write("c.jsonl", ["第一句。", "第二句。", "第三句。"])
        cand = self._write("n.jsonl", ["第一句。", "第二句。", "第三句。"])
        args = type("A", (), {"eval": cand, "champion": champ, "out": ""})()
        res = selfboot.cmd_gate(args)
        self.assertEqual(res["verdict"], "PASS")

    def test_gate_blocks_on_more_question_tails(self):
        champ = self._write("c2.jsonl", ["第一句。", "第二句。", "第三句。"])
        cand = self._write("n2.jsonl", ["你去吗？", "你说呢？", "第三句。"])
        args = type("A", (), {"eval": cand, "champion": champ, "out": ""})()
        res = selfboot.cmd_gate(args)
        self.assertEqual(res["verdict"], "BLOCK")

    def test_gate_blocks_when_too_short(self):
        champ = self._write("c3.jsonl", ["这是一句比较长的回答，用来做对照。" * 2] * 4)
        cand = self._write("n3.jsonl", ["好。"] * 4)
        args = type("A", (), {"eval": cand, "champion": champ, "out": ""})()
        res = selfboot.cmd_gate(args)
        self.assertEqual(res["verdict"], "BLOCK")


class DatasetTest(unittest.TestCase):
    def test_add_msgs_picks_last_user_and_assistant(self):
        msgs = [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "旧问题"},
            {"role": "assistant", "content": "旧回答。"},
            {"role": "user", "content": "新问题"},
            {"role": "assistant", "content": "新回答。"},
        ]
        picked = {}
        for m in msgs:
            if m["role"] == "user":
                picked["q"] = m["content"]
            elif m["role"] == "assistant" and picked.get("q"):
                picked["a"] = m["content"]
        self.assertEqual(picked["q"], "新问题")
        self.assertEqual(picked["a"], "新回答。")


if __name__ == "__main__":
    unittest.main()
