"""回复长度上下限统一为 5~30 字：提示词、质检、协议都引用同一处定义。"""

import unittest
from unittest import mock

import agent_gui as core


SILENT = mock.patch.object(core, "file_log", lambda *a, **k: None)


class Fake(core.AI_Agent):
    def __init__(self, local=()):
        self.soul = {"local_ready": True, "hybrid_strategy": "protocol",
                     "backends": {"cloud": {"api_key": "k", "model": "m"}}}
        self.memory = {"persona": "你是 Aster。"}
        self._local = list(local)
        self.calls = []

    def chat_req(self, name, prompt, system=None):
        self.calls.append((name, prompt, system))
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


PROMPT = "时间:2026-11-21 21:00\n记忆:\n历史:\n用户: 今天有点累"


class LimitsTest(unittest.TestCase):
    def test_single_source_of_truth(self):
        self.assertEqual(core.AI_Agent.REPLY_MIN, 1)
        self.assertEqual(core.AI_Agent.REPLY_MAX, 60)
        self.assertEqual(core.AI_Agent._COOP_MAX_CHARS, core.AI_Agent.REPLY_MAX)
        self.assertEqual(core.AI_Agent._PROTOCOL_MAX_CHARS, core.AI_Agent.REPLY_MAX)

    def test_local_system_states_the_range(self):
        a = Fake()
        text = a._local_system(None)
        self.assertIn(f"{core.AI_Agent.REPLY_MIN}到{core.AI_Agent.REPLY_MAX}个字", text)

    def test_coop_system_states_the_range(self):
        a = Fake()
        self.assertIn("60 到 100 字", a._coop_system())

    def test_protocol_system_states_the_range(self):
        a = Fake()
        self.assertIn("不超过60字", a._protocol_system())


@SILENT
class GuardLengthTest(unittest.TestCase):
    def test_single_char_is_allowed_now(self):
        a = Fake()
        out = a._local_guard("时间:2026-11-21 21:00\n记忆:\n历史:\n用户: 嗯",
                             None, "嗯", "嗯")
        self.assertEqual(out, "嗯")
        self.assertEqual(a.calls, [])

    def test_too_long_goes_to_retry(self):
        long_one = "今天你辛苦了，累就先歇会儿，别急着把剩下的事都想完，慢慢来就好。" + "路还长，别一个人扛着。" * 3
        a = Fake(local=["累了就歇会儿，我在这儿。"])
        out = a._local_guard(PROMPT, None, long_one, "今天有点累")
        self.assertEqual(out, "累了就歇会儿，我在这儿。")
        self.assertIn("60字以内", a.calls[0][2])

    def test_in_range_answer_passes_without_retry(self):
        a = Fake()
        out = a._local_guard(PROMPT, None, "累了就歇会儿，我在这儿。", "今天有点累")
        self.assertEqual(out, "累了就歇会儿，我在这儿。")
        self.assertEqual(a.calls, [])


@SILENT
class AuditLengthTest(unittest.TestCase):
    def test_protocol_rejects_over_limit(self):
        a = Fake()
        bad = a._protocol_audit("星，今天你辛苦了。" + "一路走来也不容易，" * 8,
                                "今天辛苦了。", PROMPT)
        self.assertIn("超出协议篇幅", bad)

    def test_protocol_accepts_at_limit(self):
        a = Fake()
        text = "今天累了就先歇会儿，我一直在这儿陪着你，不着急。"
        self.assertLessEqual(len(text), core.AI_Agent.REPLY_MAX)
        self.assertNotIn("超出协议篇幅", a._protocol_audit(text, "今天累了。", PROMPT))


if __name__ == "__main__":
    unittest.main()
