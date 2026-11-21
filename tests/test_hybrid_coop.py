"""混合模式·合作：云端主写、本地质检，不合格带着原因重写一次。"""

import unittest
from unittest import mock

import agent_gui as core


SILENT = mock.patch.object(core, "file_log", lambda *a, **k: None)


class Fake(core.AI_Agent):
    """不跑 __init__，只替换 chat_req。"""

    def __init__(self, cloud=(), local=()):
        self.soul = {"local_ready": True, "hybrid_strategy": "coop",
                     "backends": {"cloud": {"api_key": "k", "model": "m"}}}
        self._cloud = list(cloud)
        self._local = list(local)
        self.calls = []

    def chat_req(self, name, prompt, system=None):
        self.calls.append((name, prompt, system))
        if name == "cloud":
            return self._cloud.pop(0) if self._cloud else ""
        return self._local.pop(0) if self._local else ""

    @staticmethod
    def _memory_line(prompt):
        return ""

    @staticmethod
    def _material_line(prompt):
        return ""

    @staticmethod
    def _history_line(prompt):
        return ""


PROMPT = "时间:2026-11-21 20:00\n记忆:\n历史:\n用户: 今天有点累"


@SILENT
class CoopPathTest(unittest.TestCase):
    def test_clean_cloud_answer_wins_without_local(self):
        a = Fake(cloud=["累了就歇会儿，我在这儿。"])
        ans, label = a._hybrid_chat(PROMPT)
        self.assertEqual(ans, "累了就歇会儿，我在这儿。")
        self.assertEqual(label, "hybrid·合作")
        self.assertTrue(all(c[0] == "cloud" for c in a.calls), a.calls)

    def test_question_tail_gets_one_rewrite(self):
        a = Fake(cloud=["你说呢？", "今天先歇着吧。"])
        ans, label = a._hybrid_chat(PROMPT)
        self.assertEqual(ans, "今天先歇着吧。")
        self.assertEqual(label, "hybrid·合作(重写)")
        self.assertIn("上一版的问题", a.calls[1][1])

    def test_two_bad_answers_fall_back_to_local(self):
        a = Fake(cloud=["你说呢？", "你说呢？"], local=["我在，星。今天也很安静，我陪着你。"])
        ans, label = a._hybrid_chat(PROMPT)
        self.assertIn("我陪着你", ans)
        self.assertTrue(label.startswith("hybrid·本地"), label)

    def test_cloud_exception_falls_back_to_local(self):
        class Boom(Fake):
            def chat_req(self, name, prompt, system=None):
                if name == "cloud":
                    raise RuntimeError("no key")
                return "我在，星。"
        ans, label = Boom()._hybrid_chat(PROMPT)
        self.assertEqual(ans, "我在，星。")
        self.assertTrue(label.startswith("hybrid·本地"), label)

    def test_coop_can_be_switched_off(self):
        a = Fake(cloud=["累了就歇会儿，我在这儿。"],
                 local=["累了就歇会儿，我在这儿。"])
        a.soul["hybrid_coop"] = False
        a.soul.pop("hybrid_strategy", None)
        ans, label = a._hybrid_chat(PROMPT)
        self.assertEqual(ans, "累了就歇会儿，我在这儿。")
        self.assertEqual([c[0] for c in a.calls][:1], ["local"])


@SILENT
class CoopAuditTest(unittest.TestCase):
    def setUp(self):
        self.a = Fake()

    def test_good_answer_passes(self):
        self.assertEqual(self.a._coop_audit("晚安，星。好梦。", PROMPT), [])

    def test_you_and_multiline_rejected(self):
        bad = self.a._coop_audit("您好，\n我在这儿。", PROMPT)
        self.assertIn("用了您", bad)
        self.assertIn("分成了多段", bad)

    def test_service_tone_and_too_long(self):
        self.assertIn("客服腔", self.a._coop_audit("很高兴为您服务，我在这儿。", PROMPT))
        self.assertIn("太长", self.a._coop_audit("好" * 130, PROMPT))

    def test_meta_reply_rejected(self):
        self.assertIn("复述了要求", self.a._coop_audit("回答里要带上自己的名字。", PROMPT))

    def test_ungrounded_numbers_rejected(self):
        class WithMat(Fake):
            @staticmethod
            def _material_line(prompt):
                return "北京明天 -2~6℃。"
        a = WithMat()
        self.assertIn("编了资料里没有的数字",
                      a._coop_audit("北京明天 13~19℃。", PROMPT))
        self.assertEqual(a._coop_audit("北京明天 -2~6℃。", PROMPT), [])


@SILENT
class EmotionAskTest(unittest.TestCase):
    """问「为什么会怕」是在问看法，不该用「怕就说出来」糊过去。"""

    def test_view_question_not_hijacked(self):
        self.assertEqual(core.AI_Agent._emotion_reply("你觉得人为什么会害怕改变"), "")

    def test_personal_feeling_still_answers(self):
        self.assertTrue(core.AI_Agent._emotion_reply("我有点怕"))


@SILENT
class CoopBodyTest(unittest.TestCase):
    def test_body_carries_tone_examples_and_user_line(self):
        a = Fake()
        body = a._coop_body(PROMPT)
        self.assertIn("【用户刚才说】今天有点累", body)
        self.assertIn("【语气样例】", body)
        self.assertIn("晚安，星。好梦。", body)
        self.assertNotIn("【草稿】", body)


class StrategyTest(unittest.TestCase):
    def _a(self, soul):
        a = Fake()
        a.soul = soul
        return a

    def test_default_is_protocol(self):
        self.assertEqual(self._a({})._hybrid_strategy(), "protocol")

    def test_explicit_coop(self):
        self.assertEqual(self._a({"hybrid_strategy": "coop"})._hybrid_strategy(), "coop")

    def test_explicit_draft(self):
        self.assertEqual(self._a({"hybrid_strategy": "draft"})._hybrid_strategy(), "draft")

    def test_legacy_bool_still_works(self):
        self.assertEqual(self._a({"hybrid_coop": False})._hybrid_strategy(), "draft")
        self.assertEqual(self._a({"hybrid_coop": True})._hybrid_strategy(), "protocol")

    def test_unknown_value_falls_back(self):
        self.assertEqual(self._a({"hybrid_strategy": "nonsense"})._hybrid_strategy(), "protocol")


if __name__ == "__main__":
    unittest.main()
