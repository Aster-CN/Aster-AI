# -*- coding: utf-8 -*-
"""历史污染回归：复读入栈、历史漏进本地 prompt、精修比例一刀切。"""
import unittest

import agent_gui as core


class Fake(core.AI_Agent):
    """不跑 __init__，只替换 chat_req / memory。"""

    def __init__(self, replies=(), memory=None, soul=None):
        self.soul = soul if soul is not None else {}
        self.memory = memory if memory is not None else {"recent_dialogs": []}
        self._replies = list(replies)
        self.calls = []

    def chat_req(self, name, prompt, system=None):
        self.calls.append((name, prompt, system))
        return self._replies.pop(0) if self._replies else ""


def mem(*pairs):
    return {"recent_dialogs": [{"time": "t", "user": u, "ai": a} for u, a in pairs]}


PROMPT = ("时间:2026-11-19 22:29\n记忆:\n历史:用户: Aster\nAI: 时间都去哪儿了——梁静茹。\n"
          "用户: 你是谁\nAI: 我是 Aster。你刚才问我是谁。\n用户:你是谁")

ECHO = "我是 Aster。你刚才问我是谁。"


class LocalPromptTest(unittest.TestCase):
    def test_history_fully_removed(self):
        out = core.AI_Agent._local_prompt(PROMPT)
        self.assertNotIn("历史:", out)
        self.assertNotIn("你刚才问我是谁", out)
        self.assertNotIn("梁静茹", out)
        self.assertTrue(out.endswith("用户:你是谁"))

    def test_external_block_kept(self):
        p = "时间:t\n历史:用户: 在吗\nAI: 在。\n外部资料:\n资料一\n用户:查天气"
        out = core.AI_Agent._local_prompt(p)
        self.assertNotIn("历史:", out)
        self.assertIn("外部资料:", out)
        self.assertIn("资料一", out)
        self.assertTrue(out.endswith("用户:查天气"))

    def test_no_history_is_untouched(self):
        p = "时间:t\n记忆:x\n用户:你好"
        self.assertEqual(core.AI_Agent._local_prompt(p), p)


class LocalChatTest(unittest.TestCase):
    def setUp(self):
        core.file_log = lambda *a, **k: None

    def test_local_backend_gets_no_history(self):
        a = Fake(["我在呢，你说。"],
                 soul={"active_backend": "local", "local_ready": True, "backends": {}})
        ans, used = a._do_chat(PROMPT)
        self.assertEqual(used, "local")
        self.assertEqual(ans, "我在呢，你说。")
        self.assertNotIn("历史:", a.calls[0][1])
        self.assertNotIn("你刚才问我是谁", a.calls[0][1])


class EchoGuardTest(unittest.TestCase):
    def setUp(self):
        core.file_log = lambda *a, **k: None

    def test_echo_of_history_is_retried(self):
        a = Fake(["我是 Aster，你造的。"])
        out = a._local_guard(PROMPT, None, ECHO, "Aster")
        self.assertEqual(out, "我是 Aster，你造的。")
        self.assertNotIn("历史:", a.calls[0][1])
        # 要求只放 system：写进用户那一轮，3B 会把要求原样当回答
        self.assertIn("不要重复你上一轮", a.calls[0][2])
        self.assertNotIn("不要重复你上一轮", a.calls[0][1])

    def test_retry_that_repeats_itself_is_dropped(self):
        a = Fake(["星。"])
        self.assertEqual(a._local_guard(PROMPT, None, "星。", "你好"), "星。")


class MetaReplyGuardTest(unittest.TestCase):
    """实测：本地模型把提示词复述出来——「我是 Aster，回答里要带上自己的名字。」"""

    META = "我是 Aster，回答里要带上自己的名字。"

    def setUp(self):
        core.file_log = lambda *a, **k: None

    def test_meta_reply_is_never_returned(self):
        a = Fake(["我是 Aster（星 AI）。"])
        out = a._local_guard(PROMPT, None, self.META, "你是谁")
        self.assertNotIn("回答里要带上", out)
        self.assertEqual(out, "我是 Aster（星 AI）。")

    def test_meta_reply_twice_falls_back_to_soul_identity(self):
        a = Fake([self.META])
        out = a._local_guard(PROMPT, None, self.META, "你是谁")
        self.assertEqual(out, "我是 Aster（星 AI）。")
        self.assertTrue(a._is_meta_reply(self.META))

    def test_hint_never_in_user_turn(self):
        a = Fake(["我是 Aster。"])
        a._local_guard(PROMPT, None, "星。", "你是谁")
        self.assertNotIn("Aster", a.calls[0][1].split("用户:")[-1])
        self.assertIn("Aster", a.calls[0][2])

    def test_clean_answer_passes_through(self):
        a = Fake()
        self.assertEqual(a._local_guard(PROMPT, None, "我很好，没什么要赶的事。", "在吗"),
                         "我很好，没什么要赶的事。")
        self.assertEqual(a.calls, [])


class PushHistoryTest(unittest.TestCase):
    def setUp(self):
        core.file_log = lambda *a, **k: None
        self._saved_save_json = core.save_json
        core.save_json = lambda *a, **k: None

    def tearDown(self):
        core.save_json = self._saved_save_json

    def test_duplicate_reply_not_pushed(self):
        a = Fake(memory=mem(("你是谁", ECHO)))
        a._push_history("Aster", ECHO)
        self.assertEqual(len(a.memory["recent_dialogs"]), 1)

    def test_new_reply_pushed(self):
        a = Fake(memory=mem(("你是谁", "我是 Aster。")))
        a._push_history("Aster", "我很好，没什么要赶的事。")
        self.assertEqual(len(a.memory["recent_dialogs"]), 2)

    def test_same_pair_not_recorded_twice(self):
        a = Fake(memory=mem(("你是谁", "我是 Aster。"), ("晚安", "夜深了，睡吧。")))
        a._push_history("你是谁", "我是 Aster。")
        self.assertEqual(len(a.memory["recent_dialogs"]), 2)

    def test_identity_error_still_dropped(self):
        a = Fake(memory=mem())
        a._push_history("你是什么", "我是阿里云的通义千问。")
        self.assertEqual(a.memory["recent_dialogs"], [])

    def test_meta_reply_not_pushed(self):
        a = Fake(memory=mem(("你是谁", "我是 Aster。")))
        a._push_history("你是谁", "我是 Aster，回答里要带上自己的名字。")
        self.assertEqual(len(a.memory["recent_dialogs"]), 1)


class RecentPairsTest(unittest.TestCase):
    def setUp(self):
        core.file_log = lambda *a, **k: None

    def test_adjacent_duplicates_collapsed(self):
        a = Fake(memory=mem(("Aster", ECHO), ("你是谁", ECHO),
                            ("Aster，感觉怎么样", "我很好，安安静静待着。")))
        rd = a._recent_pairs(2)
        self.assertEqual([d["ai"] for d in rd],
                         [ECHO, "我很好，安安静静待着。"])

    def test_keeps_last_two_when_distinct(self):
        a = Fake(memory=mem(("早", "早啊。"), ("晚安", "夜深了，睡吧。")))
        self.assertEqual(len(a._recent_pairs(2)), 2)


class PolishRatioTest(unittest.TestCase):
    def test_short_draft_can_expand(self):
        draft = ECHO
        out = ("我是 Aster。你问我是谁，我能给的答案也就是这个名字"
               "——剩下的，大概要聊下去才慢慢显出来。")
        self.assertTrue(Fake()._polish_ok(draft, out))

    def test_wild_expansion_rejected(self):
        self.assertFalse(Fake()._polish_ok(ECHO, "我是 Aster。" * 20))

    def test_customer_service_tone_rejected(self):
        self.assertFalse(Fake()._polish_ok("我在。", "很高兴为您服务，有什么可以帮您？"))


if __name__ == "__main__":
    unittest.main()
