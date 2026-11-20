# -*- coding: utf-8 -*-
"""混合模式与联网 MOD 的几条关键行为：资料直答、精修接地、云端收口。"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agent_gui as core


class Fake(core.AI_Agent):
    """不跑 __init__，只替换 chat_req / memory / soul。"""

    def __init__(self, replies=(), memory=None, soul=None):
        self.soul = soul if soul is not None else {}
        self.memory = memory if memory is not None else {"recent_dialogs": []}
        self._replies = list(replies)
        self.calls = []

    def chat_req(self, name, prompt, system=None):
        self.calls.append((name, prompt, system))
        return self._replies.pop(0) if self._replies else ""


PROMPT = ("时间:2026-11-20 13:18\n记忆:Aster 的混合模式：本地先起稿，云端只精修语气。\n"
          "历史:用户: 你好\nAI: 你好。\n用户:用一句话解释什么是混合模式")


class StripTailQuestionTest(unittest.TestCase):
    def test_drops_trailing_question(self):
        self.assertEqual(core.AI_Agent._strip_tail_question("好。你今天忙吗？"), "好。")

    def test_keeps_lone_question(self):
        self.assertEqual(core.AI_Agent._strip_tail_question("你今天忙吗？"), "你今天忙吗？")

    def test_keeps_plain_reply(self):
        self.assertEqual(core.AI_Agent._strip_tail_question("晚安，星。好梦。"), "晚安，星。好梦。")


class MemoryLineTest(unittest.TestCase):
    def test_extracts_memory(self):
        self.assertIn("混合模式", core.AI_Agent._memory_line(PROMPT))

    def test_empty_when_no_memory(self):
        self.assertEqual(core.AI_Agent._memory_line("时间:2026\n用户:喂"), "")


class MaterialDirectTest(unittest.TestCase):
    def test_material_goes_cloud_and_strips_tail(self):
        a = Fake(["三条要闻。来源：https://x 你还想听吗？"])
        ans, label = a._hybrid_chat(PROMPT + "\n外部资料:\n- 条目一", None)
        self.assertEqual(label, "hybrid·资料直答")
        self.assertEqual(a.calls[0][0], "cloud")
        self.assertEqual(ans, "三条要闻。来源：https://x 你还想听吗？")

    def test_cloud_failure_falls_back_to_local(self):
        a = Fake(["本地草稿答得还行。", ""])
        calls = {"n": 0}
        orig = a.chat_req

        def flaky(name, prompt, system=None):
            calls["n"] += 1
            if name == "cloud" and "\n外部资料:" in prompt:
                raise RuntimeError("cloud down")
            return orig(name, prompt, system)

        a.chat_req = flaky
        ans, label = a._hybrid_chat(PROMPT + "\n外部资料:\n- 条目一", None)
        self.assertTrue(label.startswith("hybrid·本地"))
        self.assertIn("本地草稿", ans)


class PolishGroundingTest(unittest.TestCase):
    def test_polish_receives_memory(self):
        a = Fake(["混合模式是本地写、云端润色。"])
        a._hybrid_polish("草稿内容", PROMPT)
        body = a.calls[0][1]
        self.assertIn("【记忆】", body)
        self.assertIn("混合模式", body)
        self.assertNotIn("历史:", body.split("【草稿】")[0])


class DistillBackendTest(unittest.TestCase):
    def test_hybrid_with_key_uses_cloud(self):
        a = Fake(soul={"active_backend": "hybrid",
                       "backends": {"cloud": {"api_key": "k", "model": "m"}}})
        self.assertEqual(a._distill_backend(), "cloud")

    def test_hybrid_without_key_uses_local(self):
        a = Fake(soul={"active_backend": "hybrid", "local_ready": True,
                       "backends": {"cloud": {"api_key": "", "model": "m"}}})
        self.assertEqual(a._distill_backend(), "local")

    def test_local_backend_stays_local(self):
        a = Fake(soul={"active_backend": "local", "local_ready": True,
                       "backends": {"cloud": {"api_key": "k", "model": "m"}}})
        self.assertEqual(a._distill_backend(), "local")


class DraftOnTopicThresholdTest(unittest.TestCase):
    def test_very_short_draft_never_off_topic(self):
        self.assertTrue(core.AI_Agent._draft_on_topic("累了就歇着。", "去适应一下你的云脑"))

    def test_long_unrelated_draft_is_off_topic(self):
        self.assertFalse(core.AI_Agent._draft_on_topic(
            "星，今天空气不太好，我就想推荐你去听一首老歌。", "去适应一下你的云脑"))


if __name__ == "__main__":
    unittest.main()
