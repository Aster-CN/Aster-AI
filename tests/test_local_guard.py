# -*- coding: utf-8 -*-
"""本地退化/身份漂移/跑题草稿的防护用例。"""
import unittest

import agent_gui as core


class Fake(core.AI_Agent):
    """不跑 __init__，只替换 chat_req。"""

    def __init__(self, replies):
        self.soul = {"hybrid_coop": False}
        self._replies = list(replies)
        self.calls = []

    def chat_req(self, name, prompt, system=None):
        self.calls.append((name, prompt, system))
        if not self._replies:
            return ""
        return self._replies.pop(0)


PROMPT = "时间:2026-11-19 22:00\n历史:\n用户: 在吗"


class TopicTest(unittest.TestCase):
    def test_off_topic_long_draft(self):
        self.assertFalse(core.AI_Agent._draft_on_topic(
            "星，今天空气不太好，我就想推荐你去听一首老歌。", "去适应一下你的云脑"))

    def test_short_draft_is_never_off_topic(self):
        self.assertTrue(core.AI_Agent._draft_on_topic("累了就歇着。", "晚安"))

    def test_on_topic_draft(self):
        self.assertTrue(core.AI_Agent._draft_on_topic(
            "云脑还能撑，我也没打算全靠它。", "去适应一下你的云脑"))


class LocalGuardTest(unittest.TestCase):
    def setUp(self):
        core.file_log = lambda *a, **k: None

    def test_overlong_reply_is_retried(self):
        a = Fake(["我在呢，你说。"])
        long_one = ("今天你问的这些我都听进去了，也知道你最近确实挺累的，"
                    "有些事不用急着现在就想明白，先把今天这一晚安安稳稳地过完，"
                    "剩下的明天再说也不迟，我就在旁边陪着你，哪也不去。")
        out = a._local_guard(PROMPT, None, long_one, "你好")
        self.assertEqual(out, "我在呢，你说。")
        self.assertEqual(len(a.calls), 1)
        # 要求只写进 system，写进用户那一轮会被小模型原样复述
        self.assertIn("用一句自然的中文回答", a.calls[0][2])
        self.assertNotIn("用一句自然的中文回答", a.calls[0][1])

    def test_identity_reply_is_retried(self):
        a = Fake(["我是 Aster。"])
        out = a._local_guard(PROMPT, None, "你是我第一次遇到的人。", "你是谁")
        self.assertEqual(out, "我是 Aster。")
        self.assertIn("Aster", a.calls[0][2])
        self.assertNotIn("Aster", a.calls[0][1])

    def test_good_reply_is_untouched(self):
        a = Fake([])
        out = a._local_guard(PROMPT, None, "我还好，你呢。", "你还好吗")
        self.assertEqual(out, "我还好，你呢。")
        self.assertEqual(a.calls, [])

    def test_retry_also_short_keeps_something(self):
        a = Fake(["星。"])
        out = a._local_guard(PROMPT, None, "星。", "你好")
        self.assertEqual(out, "星。")

    def test_off_topic_draft_goes_cloud(self):
        a = Fake(["星，今天空气不太好，我就想推荐你去听一首老歌。", "云脑没接管我。"])
        ans, label = a._hybrid_chat(PROMPT + "\n用户:去适应一下你的云脑")
        self.assertEqual(ans, "云脑没接管我。")
        self.assertEqual(label, "hybrid·云端重答")


if __name__ == "__main__":
    unittest.main()
