"""L1 陪伴层：情绪承接之后的跟进、凌晨问候。"""

import time
import unittest
from unittest import mock

import agent_gui as core


SILENT = mock.patch.object(core, "file_log", lambda *a, **k: None)


@SILENT
class MoodAckTest(unittest.TestCase):
    def setUp(self):
        self.a = core.AI_Agent.__new__(core.AI_Agent)

    def test_no_mood_no_ack(self):
        self.assertEqual(self.a._mood_ack("嗯"), "")

    def test_recent_mood_gets_followup_once(self):
        self.a._last_mood = ("难受就说出来，我听着。", time.time())
        said = self.a._mood_ack("嗯")
        self.assertIn("那就好", said)
        # 只接一次，不反复问
        self.assertEqual(self.a._mood_ack("嗯"), "")

    def test_stale_mood_ignored(self):
        self.a._last_mood = ("难受就说出来，我听着。", time.time() - 3600)
        self.assertEqual(self.a._mood_ack("嗯"), "")

    def test_long_sentence_not_hijacked(self):
        self.a._last_mood = ("难受就说出来，我听着。", time.time())
        self.assertEqual(self.a._mood_ack("嗯，今天想去趟医院看看"), "")

    def test_ack_words(self):
        for word in ("好些了", "没事了", "还好", "谢谢"):
            self.a._last_mood = ("x", time.time())
            self.assertTrue(self.a._mood_ack(word), word)


@SILENT
class NightGreetingTest(unittest.TestCase):
    def setUp(self):
        self.a = core.AI_Agent.__new__(core.AI_Agent)
        self.a.soul = {}

    def _quick(self, text):
        return core.AI_Agent._quick_answer(self.a, text)

    def test_late_night_goodnight_mentions_time(self):
        hour = time.localtime().tm_hour
        said = self._quick("晚安")
        if hour < 5:
            self.assertIn("这会儿才睡", said)
        else:
            self.assertEqual(said, "晚安，星。好梦。")

    def test_plain_goodnight_unchanged(self):
        hour = time.localtime().tm_hour
        if hour >= 5:
            self.assertEqual(self._quick("晚安"), "晚安，星。好梦。")


if __name__ == "__main__":
    unittest.main()
