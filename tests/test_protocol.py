"""合作协议：本地先写一版并自评，云端只成稿（不许加事实、不许把不确定改成确定）。"""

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
class ProtocolReviewTest(unittest.TestCase):
    def test_marks_uncertainty_and_length(self):
        a = Fake()
        rev = a._protocol_review("记不清你上次说到哪了。")
        self.assertEqual(rev["chars"], 11)
        self.assertIn("记不清", rev["uncertain"])

    def test_plain_draft_has_no_uncertainty(self):
        a = Fake()
        self.assertEqual(a._protocol_review("累了就歇会儿，我在这儿。")["uncertain"], [])

    def test_question_tail_flagged(self):
        a = Fake()
        self.assertTrue(a._protocol_review("你今天忙吗？")["ends_ask"])


@SILENT
class ProtocolBodyTest(unittest.TestCase):
    def test_carries_draft_and_review(self):
        a = Fake()
        body = a._protocol_body(PROMPT, "记不清你说了什么。", a._protocol_review("记不清你说了什么。"))
        self.assertIn("【本地草稿】记不清你说了什么。", body)
        self.assertIn("【本地自评】", body)
        self.assertIn("拿不准：记不清", body)

    def test_clean_draft_says_no_uncertainty(self):
        a = Fake()
        body = a._protocol_body(PROMPT, "我在，星。", a._protocol_review("我在，星。"))
        self.assertIn("没有需要标注的拿不准", body)


@SILENT
class ProtocolAuditTest(unittest.TestCase):
    def test_clean_polish_passes(self):
        a = Fake()
        bad = a._protocol_audit("累了就歇会儿，我在这儿。", "累了歇会儿。", PROMPT)
        self.assertEqual(bad, [])

    def test_invented_number_fails(self):
        a = Fake()
        bad = a._protocol_audit("昨天那本书你看到第 137 页了。", "记不清你看到哪了。", PROMPT)
        self.assertTrue(any("数字" in b for b in bad), bad)

    def test_small_quantifier_allowed(self):
        a = Fake()
        bad = a._protocol_audit("先歇一下，我在这儿。", "歇会儿。", PROMPT)
        self.assertEqual(bad, [])

    def test_uncertainty_must_survive(self):
        a = Fake()
        bad = a._protocol_audit("我记得你上次说到一半。", "记不清你上次说到哪了。", PROMPT)
        self.assertTrue(any("拿不准" in b or "断言" in b for b in bad), bad)

    def test_too_long_fails(self):
        a = Fake()
        long_text = "星，今天你辛苦了。" + "一路走来也不容易，" * 6
        bad = a._protocol_audit(long_text, "今天辛苦了。", PROMPT)
        self.assertIn("超出协议篇幅", bad)

    def test_question_tail_fails(self):
        a = Fake()
        bad = a._protocol_audit("今天是不是很累？", "累了吧。", PROMPT)
        self.assertIn("问句结尾", bad)


@SILENT
class ProtocolPathTest(unittest.TestCase):
    def test_cloud_polish_wins(self):
        a = Fake(local=["今天累了就先歇会儿。"], cloud=["今天累了就歇会儿，我在这儿。"])
        ans, tag = a._protocol_try(PROMPT)
        self.assertEqual(ans, "今天累了就歇会儿，我在这儿。")
        self.assertEqual(tag, "hybrid·成稿")
        self.assertEqual([c[0] for c in a.calls], ["local", "cloud"])
        self.assertIn("【本地草稿】", a.calls[1][1])

    def test_cloud_adds_fact_falls_back_to_draft(self):
        a = Fake(local=["记不清你上次说到哪了。"], cloud=["昨天你说到第 137 页了。"])
        ans, tag = a._protocol_try(PROMPT)
        self.assertEqual(ans, "记不清你上次说到哪了。")
        self.assertEqual(tag, "hybrid·本地草稿")

    def test_cloud_down_uses_draft(self):
        class Boom(Fake):
            def chat_req(self, name, prompt, system=None):
                if name == "cloud":
                    raise RuntimeError("no key")
                return super().chat_req(name, prompt, system)

        a = Boom(local=["我在，星。"])
        ans, tag = a._protocol_try(PROMPT)
        self.assertEqual(ans, "我在，星。")
        self.assertEqual(tag, "hybrid·本地草稿")

    def test_empty_local_gives_nothing(self):
        a = Fake(local=[""])
        self.assertEqual(a._protocol_try(PROMPT), (None, ""))

    def test_strategy_defaults_to_protocol(self):
        a = Fake()
        self.assertEqual(a._hybrid_strategy(), "protocol")

    def test_hybrid_chat_uses_protocol(self):
        a = Fake(local=["今天累了就先歇会儿。"], cloud=["今天累了就歇会儿，我在这儿。"])
        ans, tag = a._hybrid_chat(PROMPT)
        self.assertEqual(tag, "hybrid·成稿")


if __name__ == "__main__":
    unittest.main()
