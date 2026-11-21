# -*- coding: utf-8 -*-
"""tools/witness.py 的单元测试（不依赖真实会话文件、不依赖 zstd）。"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import witness  # noqa: E402


def user(text, seq=1):
    return {
        "type": "user/message",
        "seq": seq,
        "time": 1795000000000,
        "data": {"content": [{"type": "text", "text": text}]},
    }


def assistant(text, seq=2):
    return {
        "type": "assistant/message",
        "seq": seq,
        "time": 1795000001000,
        "data": {"message": {"role": "assistant", "content": [{"type": "text", "text": text}]}},
    }


class ProjectDecodeTest(unittest.TestCase):
    def test_plain_ascii(self):
        self.assertEqual(witness.decode_project("--D-office--"), r"D:\office")

    def test_hex_escaped_chinese(self):
        raw = "--D-~65B0~5EFA~6587~4EF6~5939-office--"
        self.assertEqual(witness.decode_project(raw), "D:\\新建文件夹\\office")

    def test_repairs_hyphenated_dir(self):
        base = os.path.join(ROOT, ".testtmp", "wit-fix_home")
        try:
            os.makedirs(base, exist_ok=True)
            encoded = "--" + base.replace(":", "").replace(os.sep, "-") + "--"
            self.assertEqual(witness.decode_project(encoded), base)
        finally:
            try:
                os.rmdir(base)
                os.rmdir(os.path.dirname(base))
            except OSError:
                pass


class TextTest(unittest.TestCase):
    def test_user_content_list(self):
        self.assertEqual(witness.text_of(user("你好")), "你好")

    def test_assistant_message_content(self):
        self.assertEqual(witness.text_of(assistant("我在，星。")), "我在，星。")

    def test_tool_only_message_is_empty(self):
        rec = {
            "type": "assistant/message",
            "data": {"message": {"content": [{"type": "tool-call", "name": "pwsh"}]}},
        }
        self.assertEqual(witness.text_of(rec), "")


class TurnsTest(unittest.TestCase):
    def test_noise_filtered(self):
        recs = [
            user("Time sampled while preparing turn 3, step 1: 2026-11-21T19:00:00+08:00"),
            user("<system-reminder>系统提示</system-reminder>"),
            user("[Compressed conversation section] —— 旧内容"),
            user("真正的提问"),
            assistant("真正的回答"),
        ]
        got = witness.turns(recs)
        self.assertEqual([t["role"] for t in got], ["人", "Aster"])
        self.assertEqual(got[0]["text"], "真正的提问")

    def test_roles_and_time(self):
        got = witness.turns([user("嗨"), assistant("在。")])
        self.assertEqual(got[1]["role"], "Aster")
        self.assertTrue(got[0]["time"])


class RenderTest(unittest.TestCase):
    def test_render_marks_roles(self):
        md = witness.render([user("你是谁"), assistant("我是 Aster（星 AI）。")])
        self.assertIn("**人**", md)
        self.assertIn("**Aster**", md)
        self.assertIn("我是 Aster", md)

    def test_limit_clips(self):
        md = witness.render([assistant("字" * 500)], limit=20)
        self.assertLess(len(md), 200)
        self.assertIn("…", md)


class CountTest(unittest.TestCase):
    def test_counts(self):
        recs = [user("a"), assistant("b"), {"type": "tool/call"}, {"type": "turn/start"}]
        stats = witness.count_calls(recs)
        self.assertEqual(stats["user"], 1)
        self.assertEqual(stats["assistant"], 1)
        self.assertEqual(stats["tool"], 1)
        self.assertEqual(stats["turn"], 1)


if __name__ == "__main__":
    unittest.main()
