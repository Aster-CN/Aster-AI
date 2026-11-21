"""接地校验：带资料作答时，答案里的数字必须是资料里出现过的。

背景：本地 3B 抄资料时会顺手「补」历史气温、编日期（实测把「-2~6℃」写成
「去年这时候零下十几度」），云端偶尔也会这样。这里用最便宜的办法——
把数字串抽出来比对——挡掉这类不接地的回答。
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agent_gui as core


MATERIAL = """【联网天气预报】数据来源：open-meteo.com（玉溪）
今天 11月21日 玉溪 雾，7~17℃，降水概率 0%
明天 11月22日 玉溪 阴，13~17℃
后天 11月23日 玉溪 小雨，14~18℃，降水概率 60%"""

PROMPT = f"时间:2026-11-21 18:00\n记忆:\n外部资料:{MATERIAL}\n用户:看看玉溪市的天气"


class DigitsTest(unittest.TestCase):
    def test_digits_extracted(self):
        self.assertEqual(core.AI_Agent._digits("7~17℃，概率 0%"), {"7", "17", "0"})

    def test_leading_zero_normalized(self):
        self.assertIn("7", core.AI_Agent._digits("07"))

    def test_empty(self):
        self.assertEqual(core.AI_Agent._digits(""), set())


class MaterialLineTest(unittest.TestCase):
    def test_material_extracted(self):
        got = core.AI_Agent._material_line(PROMPT)
        self.assertIn("7~17℃", got)
        self.assertNotIn("用户:", got)
        self.assertLess(len(got), len(PROMPT))

    def test_no_material(self):
        self.assertEqual(core.AI_Agent._material_line("用户:你好"), "")


class UngroundedTest(unittest.TestCase):
    def test_grounded_answer_passes(self):
        ans = "玉溪今天雾，7~17℃，降水概率 0%。"
        self.assertEqual(core.AI_Agent._ungrounded(ans, MATERIAL), [])

    def test_invented_number_flagged(self):
        ans = "玉溪今天雾，7~17℃；去年这时候还下过零下 12℃ 的雪。"
        miss = core.AI_Agent._ungrounded(ans, MATERIAL)
        self.assertIn("12", miss)

    def test_small_quantifier_ignored(self):
        self.assertEqual(core.AI_Agent._ungrounded("今天三条要闻。", MATERIAL), [])

    def test_no_material_never_flags(self):
        self.assertEqual(core.AI_Agent._ungrounded("随便说 999", ""), [])


class _Fake(core.AI_Agent):
    def __init__(self, replies):
        self.memory = {}
        self.soul = {}
        self.replies = list(replies)
        self.calls = []

    def chat_req(self, name, prompt, system=None):
        self.calls.append((name, system))
        return self.replies.pop(0)


class TidyReplyTest(unittest.TestCase):
    def test_blank_lines_collapsed(self):
        got = core.AI_Agent._tidy_reply("今天三条：\n\n- 甲\n\n- 乙\n")
        self.assertNotIn("\n\n", got)
        self.assertTrue(got.endswith("乙"))

    def test_truncated_trailing_url_removed(self):
        got = core.AI_Agent._tidy_reply("要闻三条。来源：https://a.cn/x、ht")
        self.assertTrue(got.endswith("。来源：https://a.cn/x"))

    def test_normal_source_kept(self):
        got = core.AI_Agent._tidy_reply("玉溪 7~17℃。来源：https://open-meteo.com")
        self.assertIn("https://open-meteo.com", got)


class VersionHintTest(unittest.TestCase):
    def test_latest_version_triggers_online(self):
        self.assertTrue(core._needs_online("python 最新版本是多少"))

    def test_plain_chat_still_offline(self):
        self.assertFalse(core._needs_online("今天有点累"))


class CloudAnswerTest(unittest.TestCase):
    def test_grounded_first_try_one_call(self):
        f = _Fake(["玉溪今天雾，7~17℃。"])
        self.assertEqual(f._cloud_answer(PROMPT, "sys"), "玉溪今天雾，7~17℃。")
        self.assertEqual(len(f.calls), 1)

    def test_ungrounded_triggers_retry(self):
        f = _Fake(["玉溪今天零下 30℃。", "玉溪今天雾，7~17℃。"])
        out = f._cloud_answer(PROMPT, "sys")
        self.assertIn("7~17℃", out)
        self.assertEqual(len(f.calls), 2)
        self.assertIn("硬要求", f.calls[1][1])

    def test_retry_still_ungrounded_keeps_first(self):
        f = _Fake(["玉溪零下 30℃。", "玉溪零下 40℃。"])
        out = f._cloud_answer(PROMPT, "sys")
        self.assertIn("30", out)


class LocalGuardGroundingTest(unittest.TestCase):
    def test_grounded_local_answer_accepted(self):
        f = _Fake([])
        ans = "玉溪今天雾，7~17℃，降水概率 0%。"
        self.assertEqual(f._local_guard(PROMPT, None, ans, "看看玉溪市的天气"), ans)
        self.assertEqual(f.calls, [])

    def test_ungrounded_local_answer_retried(self):
        f = _Fake(["玉溪今天雾，7~17℃。"])
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            out = f._local_guard(PROMPT, None, "玉溪今天零下 12℃。", "看看玉溪市的天气")
        self.assertIn("7~17℃", out)
        self.assertEqual(len(f.calls), 1)

    def test_retry_hint_mentions_missing_number(self):
        f = _Fake(["玉溪今天零下 12℃。"])
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            f._local_guard(PROMPT, None, "玉溪今天零下 30℃。", "看看玉溪市的天气")
        sys2 = f.calls[0][1] or ""
        self.assertIn("30", sys2)


class MaterialPolishTest(unittest.TestCase):
    """开了 hybrid_material_polish 才走「本地起稿 → 云端按资料精修」。"""

    def _fake(self, draft, polished, chats):
        f = _Fake([])
        f.soul = {"active_backend": "hybrid", "hybrid_material_polish": True}

        def chat_req(name, prompt, system=None):
            chats.append(name)
            return polished if name == "cloud" else draft

        f.chat_req = chat_req
        return f

    def test_polished_path_used(self):
        chats = []
        f = self._fake("玉溪今天雾，7~17℃。", "玉溪今天雾，7 到 17 度，降水概率 0%。", chats)
        out, backend = f._hybrid_chat(PROMPT, None)
        self.assertEqual(backend, "hybrid·资料精修")
        self.assertIn("7", out)
        self.assertEqual(chats[0], "local")

    def test_ungrounded_polish_falls_back_to_cloud_direct(self):
        chats = []
        f = self._fake("玉溪今天雾，7~17℃。", "玉溪去年零下 30℃。", chats)
        f.chat_req = lambda name, prompt, system=None: (
            (_ for _ in ()).throw(RuntimeError("cloud direct")) if "外部资料" in prompt and name == "cloud"
            else ("玉溪今天雾，7~17℃。" if name == "local" else "玉溪去年零下 30℃。"))
        with mock.patch.object(core, "file_log", lambda *a, **k: None):
            out, backend = f._hybrid_chat(PROMPT, None)
        self.assertTrue(backend.startswith("hybrid·本地"))
        self.assertIn("7~17℃", out)


if __name__ == "__main__":
    unittest.main()
