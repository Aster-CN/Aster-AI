"""协议的两处修补：草稿跑题时走「纠偏」，成稿不许凭空给星安事。"""

import unittest
from unittest import mock

import agent_gui as core


SILENT = mock.patch.object(core, "file_log", lambda *a, **k: None)


class Fake(core.AI_Agent):
    def __init__(self, cloud=(), local=(), guard=None):
        self.soul = {"local_ready": True,
                     "backends": {"cloud": {"api_key": "k", "model": "m"}}}
        self.memory = {"persona": "你是 Aster。"}
        self._cloud = list(cloud)
        self._local = list(local)
        self._guard = guard
        self.calls = []

    def chat_req(self, name, prompt, system=None):
        self.calls.append((name, prompt, system))
        if name == "cloud":
            return self._cloud.pop(0) if self._cloud else ""
        return self._local.pop(0) if self._local else ""

    def _local_guard(self, prompt, system, ans, question=""):
        return ans if self._guard is None else self._guard(ans)


PROMPT = ("时间:2026-11-21 22:00\n记忆:\n"
          "历史:用户: 我最近有点累\nAI: 累了就歇会儿，我在这儿。\n用户: 你说我该不该换工作\n"
          "用户: 嗯，我再想想")


@SILENT
class MisreadTest(unittest.TestCase):
    def test_detects_state_word_not_in_context(self):
        a = Fake()
        self.assertEqual(a._misread_word("睡不着就多躺会儿，星，别想太多。", PROMPT), "睡不着")

    def test_ignores_state_word_the_user_said(self):
        a = Fake()
        prompt = ("时间:2026-11-21 22:00\n记忆:\n历史:用户: 最近老失眠\n"
                  "用户: 嗯，我再想想")
        self.assertEqual(a._misread_word("睡不着就多躺会儿，星。", prompt), "")

    def test_ignores_state_word_from_memory(self):
        a = Fake()
        prompt = ("时间:2026-11-21 22:00\n记忆:星最近总失眠\n历史:用户: 嗯\n用户: 嗯")
        self.assertEqual(a._misread_word("睡不着就多躺会儿。", prompt), "")


@SILENT
class AuditMisreadTest(unittest.TestCase):
    def test_cloud_introduced_state_word_is_rejected(self):
        a = Fake()
        bad = a._protocol_audit("睡不着也别多想，星。", "那就好，心里有数就行。", PROMPT)
        self.assertTrue(any("没发生的事" in x for x in bad), bad)

    def test_state_word_from_draft_is_not_blamed_on_cloud(self):
        a = Fake()
        bad = a._protocol_audit("睡不着就多躺会儿。", "睡不着就多躺会儿。", PROMPT)
        self.assertFalse(any("没发生的事" in x for x in bad), bad)


@SILENT
class MetaOpenTest(unittest.TestCase):
    def test_half_sentence_open_rejected(self):
        a = Fake()
        bad = a._coop_audit("先想问你是真想换工作，还是刚听说了什么。", PROMPT)
        self.assertIn("开头是半截话（先想问…）", bad)

    def test_normal_open_passes(self):
        a = Fake()
        self.assertNotIn("开头是半截话（先想问…）",
                         a._coop_audit("换工作这事，你想清楚再说。", PROMPT))


@SILENT
class CorrectPathTest(unittest.TestCase):
    def test_misread_draft_goes_through_correction(self):
        a = Fake(local=["睡不着就多躺会儿，星，别想太多。"],
                 cloud=["换工作这事不急，先看看你更想要什么。"])
        ans, tag = a._protocol_try(PROMPT)
        self.assertEqual(tag, "hybrid·纠偏")
        self.assertEqual(ans, "换工作这事不急，先看看你更想要什么。")
        self.assertTrue(any("【纠正】" in (p or "") for _, p, _ in a.calls))

    def test_correction_failure_falls_back_to_draft(self):
        a = Fake(local=["睡不着就多躺会儿，星，别想太多。"], cloud=[""])
        ans, tag = a._protocol_try(PROMPT)
        self.assertEqual(tag, "hybrid·本地草稿")
        self.assertEqual(ans, "睡不着就多躺会儿，星，别想太多。")


if __name__ == "__main__":
    unittest.main()
